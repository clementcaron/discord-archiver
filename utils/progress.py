from __future__ import annotations

import logging
from typing import Optional, Dict, Any
from datetime import datetime, timezone

import environment

logger = logging.getLogger(__name__)


class ProgressTracker:
    """
    Tracks archiving progress for a channel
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
        self.started_at = datetime.now(timezone.utc)
        self.last_checkpoint = self.started_at
        self.newest_id: Optional[int] = None
        self.oldest_id: Optional[int] = None
        self.verbose = environment.is_verbose_logging()
    
    def update_message(self, is_valid: bool = True, has_attachments: bool = False, 
                       attachment_count: int = 0) -> None:
        """Update counters after processing a message"""
        self.total_messages += 1
        
        if is_valid:
            self.valid_messages += 1
        else:
            self.invalid_messages += 1
        
        if has_attachments:
            self.messages_with_attachments += 1
            self.total_attachments += attachment_count
    
    def update_attachment_download(self, success: bool = True) -> None:
        """Update attachment download counters"""
        if success:
            self.downloaded_attachments += 1
        else:
            self.failed_downloads += 1
    
    def skip_message(self) -> None:
        """Increment skipped message counter"""
        self.skipped_messages += 1
    
    def update_checkpoint(self, message_id: int, is_newest: bool = True) -> None:
        """
        Update sync points
        """
        if is_newest:
            if self.newest_id is None or message_id > self.newest_id:
                self.newest_id = message_id
        else:
            if self.oldest_id is None or message_id < self.oldest_id:
                self.oldest_id = message_id
        
        self.last_checkpoint = datetime.now(timezone.utc)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get current statistics"""
        elapsed = (datetime.now(timezone.utc) - self.started_at).total_seconds()
        messages_per_second = self.total_messages / elapsed if elapsed > 0 else 0
        
        stats = {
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
        return stats
    
    def print_progress(self, force: bool = False) -> None:
        """Print current progress to console."""
        if not force and self.total_messages % environment.batch_size() != 0:
            return
        if self.total_messages == 0:
            return
        stats = self.get_stats()
        print(f"  {self.total_messages:,} archived  |  {stats['messages_per_second']:.0f} msg/s")
    
    def print_summary(self, total_in_db: int) -> None:
        """Print final summary for this channel."""
        print()
        if self.total_messages > 0:
            elapsed = (datetime.now(timezone.utc) - self.started_at).total_seconds()
            print(f"  Done: {self.total_messages:,} new messages archived ({elapsed:.0f}s)")
            if self.total_attachments > 0:
                print(f"  Attachments: {self.downloaded_attachments}/{self.total_attachments} downloaded")
        else:
            print(f"  Up to date ({total_in_db:,} messages total)")


