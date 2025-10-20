#!/usr/bin/env python3
"""
Progress tracking for Discord Archiver
Tracks archiving progress with detailed statistics
"""

import logging
from typing import Optional, Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)


class ProgressTracker:
    """
    Tracks archiving progress for a channel
    Provides real-time statistics and checkpoint management
    """
    
    def __init__(self, channel_id: int, channel_name: str):
        """
        Initialize progress tracker
        
        Args:
            channel_id: Discord channel ID
            channel_name: Channel name for display
        """
        self.channel_id = channel_id
        self.channel_name = channel_name
        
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
        self.last_message_id: Optional[int] = None
        
        # Batch tracking
        self.current_batch = 0
        self.total_batches = 0
        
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
    
    def set_batch_info(self, current: int, total: int):
        """Update batch information"""
        self.current_batch = current
        self.total_batches = total
    
    def checkpoint(self, message_id: int):
        """
        Create a checkpoint at a specific message
        
        Args:
            message_id: Last processed message ID
        """
        self.last_message_id = message_id
        self.last_checkpoint = datetime.utcnow()
    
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
            'current_batch': self.current_batch,
            'total_batches': self.total_batches,
            'elapsed_seconds': round(elapsed, 2),
            'messages_per_second': round(messages_per_second, 2),
            'validation_rate': round(self.valid_messages / self.total_messages * 100, 2) if self.total_messages > 0 else 0,
            'download_success_rate': round(self.downloaded_attachments / self.total_attachments * 100, 2) if self.total_attachments > 0 else 0,
            'last_message_id': self.last_message_id,
            'started_at': self.started_at.isoformat(),
            'last_checkpoint': self.last_checkpoint.isoformat()
        }
    
    def print_progress(self, force: bool = False):
        """
        Print current progress to console
        
        Args:
            force: Force print even if not at checkpoint interval
        """
        # Print every 100 messages or when forced
        if not force and self.total_messages % 100 != 0:
            return
        
        stats = self.get_stats()
        
        # Calculate download percentage
        download_pct = 0
        if self.total_attachments > 0:
            download_pct = (self.downloaded_attachments / self.total_attachments) * 100
        
        logger.info(
            f"📊 Session Progress | "
            f"New: {self.total_messages} ({self.valid_messages} valid, {self.invalid_messages} invalid) | "
            f"Skipped: {self.skipped_messages:,} | "
            f"Attachments: {self.downloaded_attachments}/{self.total_attachments} ({download_pct:.0f}%) | "
            f"Speed: {stats['messages_per_second']:.1f} msg/s"
        )
    
    def print_summary(self):
        """Print final summary"""
        stats = self.get_stats()
        
        logger.info("=" * 80)
        logger.info(f"✅ SESSION COMPLETE: {self.channel_name}")
        logger.info("=" * 80)
        logger.info(f"New Messages Processed: {stats['total_messages']}")
        logger.info(f"  ✓ Valid: {stats['valid_messages']} ({stats['validation_rate']:.1f}%)")
        logger.info(f"  ✗ Invalid: {stats['invalid_messages']}")
        logger.info(f"  ⏭ Skipped: {stats['skipped_messages']:,} (already in database)")
        logger.info(f"")
        logger.info(f"Attachments in Session: {stats['total_attachments']}")
        logger.info(f"  ✓ Downloaded: {stats['downloaded_attachments']} ({stats['download_success_rate']:.1f}%)")
        logger.info(f"  ✗ Failed: {stats['failed_downloads']}")
        logger.info(f"")
        logger.info(f"Performance:")
        logger.info(f"  Time: {stats['elapsed_seconds']:.1f}s")
        logger.info(f"  Speed: {stats['messages_per_second']:.1f} messages/second")
        logger.info("=" * 80)
