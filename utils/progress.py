#!/usr/bin/env python3
"""
Progress tracking for Discord Archiver
Tracks archiving progress with tqdm progress bars and clean output
"""

import logging
from typing import Optional, Dict, Any
from datetime import datetime
from tqdm import tqdm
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
        self.last_message_id: Optional[int] = None
        
        # Progress bar
        self.pbar: Optional[tqdm] = None
        self.pbar_enabled = False
        self.verbose = config.VERBOSE_LOGGING
        
    def start_progress_bar(self, total: Optional[int] = None):
        """Start the progress bar"""
        if not self.verbose:
            self.pbar = tqdm(
                total=total,
                desc=f"📥 {self.channel_name[:30]:30}",
                unit="msg",
                bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]",
                leave=True
            )
            self.pbar_enabled = True
    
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
        
        # Update progress bar
        if self.pbar_enabled and self.pbar is not None:
            self.pbar.update(1)
    
    def update_attachment_download(self, success: bool = True):
        """Update attachment download counters"""
        if success:
            self.downloaded_attachments += 1
        else:
            self.failed_downloads += 1
    
    def skip_message(self):
        """Increment skipped message counter"""
        self.skipped_messages += 1
        if self.pbar_enabled and self.pbar is not None:
            self.pbar.update(1)
    
    def checkpoint(self, message_id: int):
        """
        Create a checkpoint at a specific message
        
        Args:
            message_id: Last processed message ID
        """
        self.last_message_id = message_id
        self.last_checkpoint = datetime.utcnow()
    
    def close_progress_bar(self):
        """Close the progress bar"""
        if self.pbar_enabled and self.pbar is not None:
            self.pbar.close()
            self.pbar = None
            self.pbar_enabled = False
    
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
            'last_message_id': self.last_message_id,
            'started_at': self.started_at.isoformat(),
            'last_checkpoint': self.last_checkpoint.isoformat()
        }
    
    def print_progress(self, force: bool = False):
        """
        Print current progress to console (only in verbose mode)
        
        Args:
            force: Force print even if not at checkpoint interval
        """
        if not self.verbose:
            return  # Progress bar handles this
        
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
    
    def print_summary(self, total_in_db: int):
        """
        Print final summary
        
        Args:
            total_in_db: Total messages now in database for this channel
        """
        stats = self.get_stats()
        
        if not self.verbose:
            # Clean summary for normal mode
            print()
            print("─" * 70)
            if self.total_messages > 0:
                print(f"✅ Archived {self.total_messages:,} new messages")
                if self.skipped_messages > 0:
                    print(f"⏭️  Skipped {self.skipped_messages:,} existing messages")
                print(f"📊 Total in database: {total_in_db:,} messages")
                if self.total_attachments > 0:
                    print(f"📎 Downloaded {self.downloaded_attachments}/{self.total_attachments} attachments")
            else:
                print(f"✅ Channel up to date ({total_in_db:,} messages in database)")
            print("─" * 70)
        else:
            # Verbose summary
            logger.info("=" * 80)
            logger.info(f"✅ SESSION COMPLETE: {self.channel_name}")
            logger.info("=" * 80)
            logger.info(f"New Messages Processed: {stats['total_messages']}")
            logger.info(f"  ✓ Valid: {stats['valid_messages']} ({stats['validation_rate']:.1f}%)")
            logger.info(f"  ✗ Invalid: {stats['invalid_messages']}")
            logger.info(f"  ⏭ Skipped: {stats['skipped_messages']:,} (already in database)")
            logger.info(f"  📊 Total in DB: {total_in_db:,}")
            logger.info(f"")
            logger.info(f"Attachments in Session: {stats['total_attachments']}")
            logger.info(f"  ✓ Downloaded: {stats['downloaded_attachments']} ({stats['download_success_rate']:.1f}%)")
            logger.info(f"  ✗ Failed: {stats['failed_downloads']}")
            logger.info(f"")
            logger.info(f"Performance:")
            logger.info(f"  Time: {stats['elapsed_seconds']:.1f}s")
            logger.info(f"  Speed: {stats['messages_per_second']:.1f} messages/second")
            logger.info("=" * 80)

