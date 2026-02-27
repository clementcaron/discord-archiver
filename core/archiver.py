from __future__ import annotations

import asyncio
import logging
from typing import Optional, Dict, Any

import discord

import environment
from database.schema import DatabaseManager
from database.operations import DatabaseOperations
from core.models import MessageModel
from core.downloader import MediaDownloader
from utils.validators import MessageValidator
from utils.sanitizers import TextSanitizer
from utils.progress import ProgressTracker

logger = logging.getLogger(__name__)


class ChannelArchiver:
    """
    Archives messages from a Discord channel
    Downloads attachments inline using MediaDownloader
    """
    
    def __init__(self, db_manager: DatabaseManager, db_ops: DatabaseOperations):
        """
        Initialize channel archiver
        
        Args:
            db_manager: Database manager instance
            db_ops: Database operations instance
        """
        self.db_manager = db_manager
        self.db_ops = db_ops
        self.tracker: Optional[ProgressTracker] = None
        self.downloader: Optional[MediaDownloader] = None
    
    async def __aenter__(self) -> ChannelArchiver:
        """Initialize resources"""
        self.downloader = await MediaDownloader().__aenter__()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Clean up resources"""
        if self.downloader:
            await self.downloader.__aexit__(exc_type, exc_val, exc_tb)
    
    async def archive_channel(self, channel: discord.TextChannel, 
                             resume: bool = True) -> Dict[str, Any]:
        """
        Archive all messages from a channel.
        Resumes from the last checkpoint if available.
        """
        # Get existing progress
        progress = self.db_ops.get_progress(channel.id)
        existing_count = self.db_ops.get_message_count(channel.id)

        print(f"\nChannel: #{channel.name}")
        if existing_count > 0:
            print(f"  {existing_count:,} messages in database")

        # Initialize progress tracker
        self.tracker = ProgressTracker(channel.id, channel.name, existing_count)

        # Seed tracker sync points from stored progress
        if progress and resume:
            self.tracker.newest_id = progress.newest_message_id
            self.tracker.oldest_id = progress.oldest_message_id

        # Initialize/update progress row in database
        self.db_ops.init_progress(
            channel.id,
            channel.name,
            channel.guild.id if channel.guild else None,
            channel.guild.name if channel.guild else None
        )

        try:
            await self._sync_channel(channel, is_complete=(progress.status == 'completed' if progress and resume else False))
            
            # Update final statistics in DB
            self.db_ops.update_final_progress_stats(channel.id)
            
            # Get final count
            final_count = self.db_ops.get_message_count(channel.id)
            
            self.db_ops.complete_progress(channel.id, success=True)
            self.tracker.print_summary(final_count)
            
            return self.tracker.get_stats()
            
        except Exception as e:
            logger.error(f"Error archiving #{channel.name}: {e}", exc_info=True)
            self.db_ops.complete_progress(channel.id, success=False, error_message=str(e))
            raise
    
    async def _sync_channel(self, channel: discord.TextChannel, is_complete: bool = False):
        """
        Smart sync for a channel:
        1. Forward sync: Fetch messages newer than 'newest_message_id'
        2. Backward sync: Only if history is NOT yet complete
        """
        newest_id = self.tracker.newest_id
        oldest_id = self.tracker.oldest_id

        # 1. Forward Sync: fetch messages newer than our most recent
        if newest_id:
            print(f"  Syncing new messages...")
            after_point = discord.Object(id=newest_id)
            batch_count = 0
            async for message in channel.history(limit=None, after=after_point, oldest_first=True):
                if await self._process_message(message):
                    self.tracker.update_checkpoint(message.id, is_newest=True)
                batch_count += 1
                if batch_count % environment.batch_size() == 0:
                    await asyncio.sleep(environment.rate_limit_delay())
                    self._save_checkpoint(channel.id)
            self._save_checkpoint(channel.id)

        # 2. Backward Sync: fill in missing history only if incomplete
        if not is_complete:
            if oldest_id:
                print(f"  Filling history gap...")
            else:
                print(f"  Fetching full history...")

            before_point = discord.Object(id=oldest_id) if oldest_id else None
            batch_count = 0
            async for message in channel.history(limit=None, before=before_point, oldest_first=False):
                if await self._process_message(message):
                    self.tracker.update_checkpoint(message.id, is_newest=False)
                batch_count += 1
                if batch_count % environment.batch_size() == 0:
                    await asyncio.sleep(environment.rate_limit_delay())
                    self._save_checkpoint(channel.id)
            self._save_checkpoint(channel.id)

        # 3. Thread Sync
        await self._archive_threads(channel, skip_archived=is_complete)

    def _save_checkpoint(self, channel_id: int):
        """Save current progress to database."""
        if not self.tracker:
            return
            
        self.db_ops.update_progress(
            channel_id,
            newest_message_id=self.tracker.newest_id,
            oldest_message_id=self.tracker.oldest_id,
            total_messages=self.tracker.total_messages,
            valid_messages=self.tracker.valid_messages,
            invalid_messages=self.tracker.invalid_messages,
            total_attachments=self.tracker.total_attachments
        )
        self.tracker.print_progress()
    
    async def _archive_threads(self, channel: discord.TextChannel, skip_archived: bool = False):
        """Archive threads in a channel."""
        thread_ids = []
        
        # Active threads
        for thread in channel.threads:
            await self._archive_thread_messages(thread)
            thread_ids.append(thread.id)
            
        if not skip_archived:
            try:
                async for thread in channel.archived_threads(limit=None):
                    await self._archive_thread_messages(thread)
                    thread_ids.append(thread.id)
            except discord.Forbidden:
                if environment.is_verbose_logging():
                    logger.warning("No permission to access archived threads")
    
    async def _archive_thread_messages(self, thread: discord.Thread):
        """Fetch and process all messages in a thread"""
        if environment.is_verbose_logging():
            logger.info(f"🧵 Archiving thread: {thread.name}")
            
        async for message in thread.history(limit=None, oldest_first=True):
            await self._process_message(message, thread_id=thread.id, thread_name=thread.name)

    async def _process_message(self, message: discord.Message, 
                                thread_id: Optional[int] = None,
                                thread_name: Optional[str] = None) -> bool:
        """Process and store a single message"""
        if self.db_ops.message_exists(message.id):
            self.tracker.skip_message()
            return False
        
        # Extract and validate
        message_data = self._extract_message_data(message, thread_id, thread_name)
        is_valid, errors = MessageValidator.validate(message_data)
        
        # Create model and insert
        model = MessageModel(**message_data)
        model.is_valid = is_valid
        model.validation_errors = str(errors) if errors else None
        
        success = self.db_ops.insert_message(model)
        
        if success:
            has_attachments = len(message.attachments) > 0
            self.tracker.update_message(
                is_valid=is_valid,
                has_attachments=has_attachments,
                attachment_count=len(message.attachments)
            )
            
            if has_attachments:
                await self._process_attachments(message)
            return True
        return False
    
    def _extract_message_data(self, message: discord.Message,
                                     thread_id: Optional[int] = None,
                                     thread_name: Optional[str] = None) -> Dict[str, Any]:
        """Extract all relevant data from a Discord message"""
        content = message.content or ""
        clean_content = TextSanitizer.clean_content(content, preserve_markdown=True)
        metadata = TextSanitizer.get_content_metadata(content)
        
        reference_message_id = None
        reference_channel_id = None
        if message.reference and message.reference.message_id:
            reference_message_id = message.reference.message_id
            reference_channel_id = message.reference.channel_id
        
        is_thread_starter = False
        if isinstance(message.channel, discord.Thread):
            if message.channel.starter_message and message.id == message.channel.starter_message.id:
                is_thread_starter = True
        
        return {
            'id': message.id,
            'channel_id': message.channel.id,
            'channel_name': getattr(message.channel, 'name', None),
            'guild_id': message.guild.id if message.guild else None,
            'guild_name': message.guild.name if message.guild else None,
            'author_id': message.author.id,
            'author_name': message.author.name,
            'author_display_name': getattr(message.author, 'display_name', None),
            'content': clean_content,
            'content_length': len(clean_content),
            'has_media': len(message.attachments) > 0,
            'has_links': metadata['has_urls'],
            'timestamp': message.created_at,
            'edited_timestamp': message.edited_at,
            'thread_id': thread_id or (message.channel.id if isinstance(message.channel, discord.Thread) else None),
            'thread_name': thread_name or (message.channel.name if isinstance(message.channel, discord.Thread) else None),
            'is_thread_starter': is_thread_starter,
            'reference_message_id': reference_message_id,
            'reference_channel_id': reference_channel_id,
            'reaction_count': sum(r.count for r in message.reactions),
            'is_pinned': message.pinned
        }
    
    async def _process_attachments(self, message: discord.Message):
        """Download and store attachments"""
        for attachment in message.attachments:
            try:
                # Use the dedicated downloader
                model = await self.downloader.download(attachment, message.id)
                
                # Insert to DB
                self.db_ops.insert_attachment(model)
                
                # Update progress
                self.tracker.update_attachment_download(success=model.downloaded)
                
            except Exception as e:
                logger.error(f"Error processing attachment {attachment.filename}: {e}")
                self.tracker.update_attachment_download(success=False)

