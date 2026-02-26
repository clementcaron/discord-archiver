"""
Progress tracking for Discord Archiver
Tracks archiving progress with tqdm progress bars and clean output
"""

import logging
from typing import Optional, Dict, Any
from datetime import datetime
import config

logger = logging.getLogger(__name__)


class ProgressTracker:
    """
    Tracks archiving progress for a channel with tqdm progress bars
    Provides real-time statistics and checkpoint management
    """
    
    def __init__(self, channel_id: int, channel_name: str, total_existing: int = 0):
        """
        Initialize progress tracker
        
        Args:
            channel_id: Discord channel ID
            channel_name: Channel name for display
            total_existing: Number of messages already in database
        """
        self.channel_id = channel_id
        self.channel_name = channel_name
        self.total_existing = total_existing
        
        # Counters
        self.total_messages = 0
        self.valid_messages = 0
        self.invalid_messages = 0
        self.messages_with_attachments = 0
        self.total_attachments = 0
        self.downloaded_attachments = 0
        self.failed_downloads = 0
        self.skipped_messages = 0  # Already in database
        
        # Timing
        self.started_at = datetime.utcnow()
        self.last_checkpoint = self.started_at
        self.newest_id: Optional[int] = None
        self.oldest_id: Optional[int] = None
        self.verbose = config.VERBOSE_LOGGING
        
    def start_progress_bar(self, total: Optional[int] = None):
        """Not used anymore - progress bar removed"""
        pass
    
    def update_message(self, is_valid: bool = True, has_attachments: bool = False, 
                       attachment_count: int = 0):
        """Update counters after processing a message"""
        self.total_messages += 1
        
        if is_valid:
            self.valid_messages += 1
        else:
            self.invalid_messages += 1
        
        if has_attachments:
            self.messages_with_attachments += 1
            self.total_attachments += attachment_count
    
    def update_attachment_download(self, success: bool = True):
        """Update attachment download counters"""
        if success:
            self.downloaded_attachments += 1
        else:
            self.failed_downloads += 1
    
    def skip_message(self):
        """Increment skipped message counter"""
        self.skipped_messages += 1
    
    def update_checkpoint(self, message_id: int, is_newest: bool = True):
        """
        Update sync points
        
        Args:
            message_id: Last processed message ID
            is_newest: True if this is a newer message than existing ones
        """
        if is_newest:
            if self.newest_id is None or message_id > self.newest_id:
                self.newest_id = message_id
        else:
            if self.oldest_id is None or message_id < self.oldest_id:
                self.oldest_id = message_id
        
        self.last_checkpoint = datetime.utcnow()
    
    def close_progress_bar(self):
        """Not used anymore - progress bar removed"""
        pass
    
    def get_stats(self) -> Dict[str, Any]:
        """Get current statistics"""
        elapsed = (datetime.utcnow() - self.started_at).total_seconds()
        messages_per_second = self.total_messages / elapsed if elapsed > 0 else 0
        
        return {
            'channel_id': self.channel_id,
            'channel_name': self.channel_name,
            'total_messages': self.total_messages,
            'valid_messages': self.valid_messages,
            'invalid_messages': self.invalid_messages,
            'skipped_messages': self.skipped_messages,
            'messages_with_attachments': self.messages_with_attachments,
            'total_attachments': self.total_attachments,
            'downloaded_attachments': self.downloaded_attachments,
            'failed_downloads': self.failed_downloads,
            'elapsed_seconds': round(elapsed, 2),
            'messages_per_second': round(messages_per_second, 2),
            'validation_rate': round(self.valid_messages / self.total_messages * 100, 2) if self.total_messages > 0 else 0,
            'download_success_rate': round(self.downloaded_attachments / self.total_attachments * 100, 2) if self.total_attachments > 0 else 0,
            'newest_id': self.newest_id,
            'oldest_id': self.oldest_id,
            'started_at': self.started_at.isoformat(),
            'last_checkpoint': self.last_checkpoint.isoformat()
        }
    
    def print_progress(self, force: bool = False):
        """Print current progress to console."""
        if not force and self.total_messages % config.BATCH_SIZE != 0:
            return
        if self.total_messages == 0:
            return
        stats = self.get_stats()
        print(f"  {self.total_messages:,} archived  |  {stats['messages_per_second']:.0f} msg/s")
    
    def print_summary(self, total_in_db: int):
        """Print final summary for this channel."""
        print()
        if self.total_messages > 0:
            elapsed = (datetime.utcnow() - self.started_at).total_seconds()
            print(f"  Done: {self.total_messages:,} new messages archived ({elapsed:.0f}s)")
            if self.total_attachments > 0:
                print(f"  Attachments: {self.downloaded_attachments}/{self.total_attachments} downloaded")
        else:
            print(f"  Up to date ({total_in_db:,} messages total)")

