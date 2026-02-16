#!/usr/bin/env python3
"""
Channel archiver for Discord
Simplified version: downloads attachments inline as messages are processed
"""

import asyncio
import discord
import aiohttp
import aiofiles
import hashlib
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
import logging

from database.schema import DatabaseManager
from database.operations import DatabaseOperations
from utils.validators import MessageValidator, AttachmentValidator
from utils.sanitizers import TextSanitizer
from utils.progress import ProgressTracker
import config

logger = logging.getLogger(__name__)


class ChannelArchiver:
    """
    Archives messages from a Discord channel
    Downloads attachments inline (as each message is processed)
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
        self.http_session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        """Create HTTP session for downloads"""
        self.http_session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=60),
            headers={'User-Agent': 'DiscordArchiver/1.0'}
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Close HTTP session"""
        if self.http_session:
            await self.http_session.close()
    
    async def archive_channel(self, channel: discord.TextChannel, 
                             resume: bool = True) -> Dict[str, Any]:
        """
        Archive all messages from a channel
        
        Args:
            channel: Discord text channel to archive
            resume: Resume from last checkpoint if available
            
        Returns:
            Dictionary with archiving statistics
        """
        verbose = config.VERBOSE_LOGGING
        
        if verbose:
            logger.info(f"🗂️  Starting archival of #{channel.name} (ID: {channel.id})")
        else:
            print(f"📂 Channel: #{channel.name}")
        
        # Get existing message count from database
        cursor = self.db_manager.connection.cursor()
        cursor.execute(
            "SELECT COUNT(*) as count FROM messages WHERE channel_id = %s",
            (channel.id,)
        )
        existing_count = cursor.fetchone()['count']
        cursor.close()
        
        if existing_count > 0:
            if verbose:
                logger.info(f"📚 Found {existing_count:,} existing messages in database")
            else:
                print(f"   Existing: {existing_count:,} messages")
        
        # Initialize progress tracker with existing count
        self.tracker = ProgressTracker(channel.id, channel.name, existing_count)
        
        # Check if we should resume
        last_message_id = None
        current_mode = "unknown"
        
        if resume:
            progress = self.db_ops.get_progress(channel.id)
            if progress and progress.get('newest_message_id'):
                last_message_id = progress['newest_message_id']
                # Determine mode based on user preference or configuration
                # For now, we'll default to syncing new messages as requested
                current_mode = "sync_new"
                
                if verbose:
                    logger.info(f"📁 Found last message ID: {last_message_id}")
                    logger.info("🔄 Syncing new messages (newer than last archived message)")
                else:
                    print(f"   Resume: Found message {last_message_id}")
                    print("   Sync: Fetching new messages...")
            else:
                current_mode = "initial"
                if verbose:
                    logger.info("🆕 No previous progress found, starting full archive")
        
        # Initialize progress in database
        self.db_ops.init_progress(
            channel.id,
            channel.name,
            channel.guild.id if channel.guild else None,
            channel.guild.name if channel.guild else None
        )
        
        # Fetch and process messages
        try:
            # Start progress bar
            self.tracker.start_progress_bar()
            
            if current_mode == "sync_new" and last_message_id:
                # specific call for syncing new messages
                await self._fetch_new_messages(channel, after_message_id=last_message_id)
            else:
                # default behavior (initial or full history)
                await self._fetch_messages(channel, after_message_id=last_message_id if current_mode != "initial" else None)
            
            # Close progress bar
            self.tracker.close_progress_bar()
            
            # Update final progress statistics from database
            self._update_final_progress(channel.id)
            
            # Get final count
            cursor = self.db_manager.connection.cursor()
            cursor.execute(
                "SELECT COUNT(*) as count FROM messages WHERE channel_id = %s",
                (channel.id,)
            )
            final_count = cursor.fetchone()['count']
            cursor.close()
            
            # Mark as complete
            self.db_ops.complete_progress(channel.id, success=True)
            self.tracker.print_summary(final_count)
            
            return self.tracker.get_stats()
            
        except Exception as e:
            self.tracker.close_progress_bar()
            logger.error(f"❌ Error archiving channel #{channel.name}: {e}", exc_info=True)
            self.db_ops.complete_progress(channel.id, success=False, error_message=str(e))
            raise
    
    def _update_final_progress(self, channel_id: int):
        """Update progress table with actual statistics from database."""
        cursor = self.db_manager.connection.cursor()
        try:
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_messages,
                    COUNT(*) FILTER (WHERE is_valid) as valid_messages,
                    COUNT(*) FILTER (WHERE NOT is_valid) as invalid_messages,
                    MIN(id) as oldest_message_id,
                    MAX(id) as newest_message_id,
                    COUNT(*) FILTER (WHERE has_media) as messages_with_attachments
                FROM messages
                WHERE channel_id = %s
            """, (channel_id,))
            stats = cursor.fetchone()
            
            if stats and stats['total_messages'] > 0:
                # Get attachment stats
                cursor.execute("""
                    SELECT COUNT(*) as total_attachments
                    FROM attachments a
                    JOIN messages m ON a.message_id = m.id
                    WHERE m.channel_id = %s
                """, (channel_id,))
                att_stats = cursor.fetchone()
                
                # Update progress with actual stats
                self.db_ops.update_progress(
                    channel_id,
                    oldest_message_id=stats['oldest_message_id'],
                    newest_message_id=stats['newest_message_id'],
                    total_messages=stats['total_messages'],
                    valid_messages=stats['valid_messages'],
                    invalid_messages=stats['invalid_messages'],
                    total_attachments=att_stats['total_attachments'] if att_stats else 0
                )
        finally:
            cursor.close()
    
    async def archive_thread(self, thread: discord.Thread) -> int:
        """
        Archive messages from a thread
        
        Args:
            thread: Discord thread to archive
            
        Returns:
            Number of messages archived
        """
        if config.VERBOSE_LOGGING:
            logger.info(f"🧵 Archiving thread: {thread.name} (ID: {thread.id})")
        
        message_count = 0
        async for message in thread.history(limit=None, oldest_first=True):
            if await self._process_message(message, thread_id=thread.id, thread_name=thread.name):
                message_count += 1
        
        if config.VERBOSE_LOGGING:
            logger.info(f"✅ Thread archived: {message_count} messages")
        return message_count
    
    async def _fetch_new_messages(self, channel: discord.TextChannel, 
                                  after_message_id: int):
        """
        Fetch NEW messages (posted AFTER the last archived message).
        This goes FORWARD in time (chronological).
        """
        batch_number = 0
        total_fetched = 0
        
        # We start AFTER the known message ID
        start_point = discord.Object(id=after_message_id)
        
        if config.VERBOSE_LOGGING:
            logger.info(f"⏩ Catch-up mode: Fetching messages newer than ID {after_message_id}")
            
        messages_checked = 0
        newest_message = None

        # oldest_first=True => Chronological order (old -> new)
        # This means we get messages immediately following start_point
        async for message in channel.history(limit=None, after=start_point, oldest_first=True):
            batch_number += 1
            messages_checked += 1
            
            # Process message
            if await self._process_message(message):
                total_fetched += 1
                newest_message = message
            
            # Checkpoint progress
            if total_fetched > 0 and total_fetched % config.SAVE_PROGRESS_EVERY == 0:
                self.tracker.checkpoint(message.id)
                self.db_ops.update_progress(
                    channel.id,
                    newest_message_id=message.id,
                    total_messages=self.tracker.total_messages,
                    valid_messages=self.tracker.valid_messages,
                    invalid_messages=self.tracker.invalid_messages
                )
                self.tracker.print_progress()
            
            # Rate limiting
            if batch_number % config.BATCH_SIZE == 0:
                await asyncio.sleep(config.RATE_LIMIT_DELAY)

        # Update final progress if we found anything
        if newest_message:
            self.db_ops.update_progress(
                channel.id,
                newest_message_id=newest_message.id,
                total_messages=self.tracker.total_messages,
                valid_messages=self.tracker.valid_messages,
                invalid_messages=self.tracker.invalid_messages,
                total_attachments=self.tracker.total_attachments
            )
        
        # Archive active threads (always check these as user might want updates within threads too)
        await self._archive_threads(channel)

    async def _fetch_messages(self, channel: discord.TextChannel, 
                              after_message_id: Optional[int] = None):
        """
        Fetch all messages from a channel with pagination
        
        Args:
            channel: Discord channel
            after_message_id: Resume point - fetch messages older than this (for resume)
        """
        batch_number = 0
        total_fetched = 0
        oldest_message = None
        
        # Determine starting point
        # When resuming, we want messages BEFORE (older than) the resume point
        # because we're fetching newest-to-oldest and we've already got the newer ones
        before = None
        if after_message_id:
            try:
                before = await channel.fetch_message(after_message_id)
                if config.VERBOSE_LOGGING:
                    logger.info(f"📥 Fetching messages older than ID {after_message_id}")
            except discord.NotFound:
                logger.warning(f"Resume message {after_message_id} not found, starting from beginning")
        
        # Fetch messages in batches (newest to oldest)
        messages_checked = 0
        async for message in channel.history(limit=None, before=before, oldest_first=False):
            batch_number += 1
            messages_checked += 1
            
            # Process message
            if await self._process_message(message):
                total_fetched += 1
                
                # Track oldest message
                if oldest_message is None or message.created_at < oldest_message.created_at:
                    oldest_message = message
            
            # Checkpoint progress (use total_fetched for actual new messages)
            if total_fetched > 0 and total_fetched % config.SAVE_PROGRESS_EVERY == 0:
                self.tracker.checkpoint(message.id)
                self.db_ops.update_progress(
                    channel.id,
                    newest_message_id=message.id,
                    total_messages=self.tracker.total_messages,
                    valid_messages=self.tracker.valid_messages,
                    invalid_messages=self.tracker.invalid_messages
                )
                self.tracker.print_progress()
            
            # Rate limiting
            if batch_number % config.BATCH_SIZE == 0:
                await asyncio.sleep(config.RATE_LIMIT_DELAY)
        
        # Log summary of what was checked vs. what was new
        if config.VERBOSE_LOGGING:
            if total_fetched == 0 and messages_checked > 0:
                logger.info(f"✓ All {messages_checked:,} messages already archived (resume mode)")
            elif total_fetched > 0:
                logger.info(f"✓ Processed {total_fetched:,} new messages ({messages_checked - total_fetched:,} already existed)")
        
        # Get final database count
        cursor = self.db_manager.connection.cursor()
        cursor.execute(
            "SELECT COUNT(*) as count FROM messages WHERE channel_id = %s",
            (channel.id,)
        )
        final_count = cursor.fetchone()['count']
        cursor.close()
        
        if config.VERBOSE_LOGGING:
            logger.info(f"📊 Total messages in database for this channel: {final_count:,}")
        
        # Update final progress
        if oldest_message:
            self.db_ops.update_progress(
                channel.id,
                oldest_message_id=oldest_message.id,
                newest_message_id=message.id if total_fetched > 0 else None,
                total_messages=self.tracker.total_messages,
                valid_messages=self.tracker.valid_messages,
                invalid_messages=self.tracker.invalid_messages,
                total_attachments=self.tracker.total_attachments
            )
        
        # Archive active threads
        await self._archive_threads(channel)
    
    async def _archive_threads(self, channel: discord.TextChannel):
        """Archive all active and archived threads in a channel"""
        if config.VERBOSE_LOGGING:
            logger.info(f"🔍 Checking for threads in #{channel.name}...")
        
        thread_count = 0
        
        try:
            # Active threads
            for thread in channel.threads:
                await self.archive_thread(thread)
                thread_count += 1
            
            # Archived threads (requires permission)
            try:
                async for thread in channel.archived_threads(limit=None):
                    await self.archive_thread(thread)
                    thread_count += 1
            except discord.Forbidden:
                if config.VERBOSE_LOGGING:
                    logger.warning("No permission to access archived threads")
            
            if thread_count > 0 and config.VERBOSE_LOGGING:
                logger.info(f"✅ Archived {thread_count} threads")
                
        except Exception as e:
            logger.error(f"Error archiving threads: {e}")
    
    async def _process_message(self, message: discord.Message, 
                               thread_id: Optional[int] = None,
                               thread_name: Optional[str] = None) -> bool:
        """
        Process and store a single message
        
        Args:
            message: Discord message
            thread_id: Thread ID if message is in a thread
            thread_name: Thread name if message is in a thread
            
        Returns:
            True if processed successfully
        """
        # Skip if already in database (for resume)
        if self.db_ops.message_exists(message.id):
            self.tracker.skip_message()
            return False
        
        # Extract message data
        message_data = await self._extract_message_data(message, thread_id, thread_name)
        
        # Validate message
        is_valid, errors = MessageValidator.validate(message_data)
        
        # Insert into database
        success = self.db_ops.insert_message(message_data, (is_valid, errors))
        
        if success:
            # Update tracker
            has_attachments = len(message.attachments) > 0
            self.tracker.update_message(
                is_valid=is_valid,
                has_attachments=has_attachments,
                attachment_count=len(message.attachments)
            )
            
            # Process attachments
            if has_attachments:
                await self._process_attachments(message)
            
            return True
        
        return False
    
    async def _extract_message_data(self, message: discord.Message,
                                     thread_id: Optional[int] = None,
                                     thread_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Extract all relevant data from a Discord message
        
        Returns:
            Dictionary with message fields
        """
        # Get clean content
        content = message.content or ""
        clean_content = TextSanitizer.clean_content(content, preserve_markdown=True)
        
        # Get content metadata
        metadata = TextSanitizer.get_content_metadata(content)
        
        # Count reactions
        reaction_count = sum(reaction.count for reaction in message.reactions)
        
        # Handle replies
        reference_message_id = None
        reference_channel_id = None
        if message.reference and message.reference.message_id:
            reference_message_id = message.reference.message_id
            reference_channel_id = message.reference.channel_id
        
        # Determine if this is a thread starter
        is_thread_starter = False
        if isinstance(message.channel, discord.Thread):
            if message.channel.starter_message and message.id == message.channel.starter_message.id:
                is_thread_starter = True
        
        return {
            'id': message.id,
            'channel_id': message.channel.id,
            'channel_name': message.channel.name if hasattr(message.channel, 'name') else None,
            'guild_id': message.guild.id if message.guild else None,
            'guild_name': message.guild.name if message.guild else None,
            'author_id': message.author.id,
            'author_name': message.author.name,
            'author_discriminator': message.author.discriminator if message.author.discriminator != '0' else None,
            'author_display_name': message.author.display_name if hasattr(message.author, 'display_name') else None,
            'content': clean_content,
            'content_length': len(clean_content),
            'has_media': len(message.attachments) > 0,
            'has_links': metadata['has_urls'],
            'timestamp': message.created_at.isoformat(),
            'edited_timestamp': message.edited_at.isoformat() if message.edited_at else None,
            'thread_id': thread_id or (message.channel.id if isinstance(message.channel, discord.Thread) else None),
            'thread_name': thread_name or (message.channel.name if isinstance(message.channel, discord.Thread) else None),
            'is_thread_starter': is_thread_starter,
            'reference_message_id': reference_message_id,
            'reference_channel_id': reference_channel_id,
            'reaction_count': reaction_count,
            'is_pinned': message.pinned
        }
    
    async def _process_attachments(self, message: discord.Message):
        """
        Process and download attachments inline
        
        Args:
            message: Discord message with attachments
        """
        if not config.DOWNLOAD_MEDIA:
            # Just save metadata, don't download
            for attachment in message.attachments:
                attachment_data = self._create_attachment_data(message.id, attachment)
                is_valid, _ = AttachmentValidator.validate(attachment_data)
                
                if is_valid:
                    self.db_ops.insert_attachment(attachment_data)
            return
        
        # Download each attachment
        for attachment in message.attachments:
            try:
                # Create attachment metadata
                attachment_data = self._create_attachment_data(message.id, attachment)
                
                # Validate
                is_valid, errors = AttachmentValidator.validate(attachment_data)
                if not is_valid or not AttachmentValidator.is_downloadable(attachment_data):
                    logger.debug(f"Skipping {attachment.filename}: {errors}")
                    continue
                
                # Download the file
                local_path, checksum = await self._download_file(
                    attachment.url,
                    attachment.filename,
                    message.id
                )
                
                if local_path:
                    # Update attachment data with download info
                    attachment_data['local_path'] = str(local_path.relative_to(config.ARCHIVE_PATH))
                    attachment_data['checksum'] = checksum
                    attachment_data['downloaded'] = True
                    
                    # Save to database
                    self.db_ops.insert_attachment(attachment_data)
                    
                    # Update progress
                    self.tracker.update_attachment_download(success=True)
                    
                    logger.debug(f"✅ Downloaded: {attachment.filename} ({attachment.size / 1024:.1f} KB)")
                else:
                    # Download failed but save metadata
                    attachment_data['downloaded'] = False
                    attachment_data['download_error'] = "Download failed"
                    self.db_ops.insert_attachment(attachment_data)
                    self.tracker.update_attachment_download(success=False)
                    
            except Exception as e:
                logger.error(f"Error processing attachment {attachment.filename}: {e}")
                self.tracker.update_attachment_download(success=False)
    
    def _create_attachment_data(self, message_id: int, attachment: discord.Attachment) -> Dict[str, Any]:
        """Create attachment metadata dictionary"""
        return {
            'message_id': message_id,
            'filename': attachment.filename,
            'original_url': attachment.url,
            'url': attachment.url,
            'content_type': attachment.content_type,
            'file_extension': attachment.filename.split('.')[-1].lower() if '.' in attachment.filename else '',
            'size_bytes': attachment.size,
            'size': attachment.size,
            'width': attachment.width,
            'height': attachment.height,
            'downloaded': False
        }
    
    async def _download_file(self, url: str, filename: str, message_id: int) -> tuple[Optional[Path], Optional[str]]:
        """
        Download a file and return (local_path, checksum)
        
        Returns:
            (Path, checksum) on success, (None, None) on failure
        """
        if not self.http_session:
            logger.error("HTTP session not initialized")
            return None, None
        
        try:
            # Determine target folder
            target_folder = config.get_media_folder(filename)
            target_folder.mkdir(parents=True, exist_ok=True)
            
            # Create safe filename
            safe_filename = self._make_safe_filename(message_id, filename)
            target_path = target_folder / safe_filename
            
            # Download
            async with self.http_session.get(url) as response:
                if response.status != 200:
                    logger.error(f"HTTP {response.status} for {filename}")
                    return None, None
                
                # Download and calculate checksum
                sha256 = hashlib.sha256()
                async with aiofiles.open(target_path, 'wb') as f:
                    async for chunk in response.content.iter_chunked(8192):
                        await f.write(chunk)
                        sha256.update(chunk)
                
                checksum = sha256.hexdigest()
                return target_path, checksum
                
        except asyncio.TimeoutError:
            logger.error(f"Timeout downloading {filename}")
            return None, None
        except Exception as e:
            logger.error(f"Error downloading {filename}: {e}")
            return None, None
    
    @staticmethod
    def _make_safe_filename(message_id: int, original_filename: str) -> str:
        """Create a safe, unique filename"""
        # Remove problematic characters
        safe_name = "".join(c for c in original_filename if c.isalnum() or c in '._- ')
        safe_name = safe_name.strip()
        
        # Limit length
        if len(safe_name) > 200:
            name, ext = safe_name.rsplit('.', 1) if '.' in safe_name else (safe_name, '')
            safe_name = name[:190] + (f'.{ext}' if ext else '')
        
        # Add message ID prefix for uniqueness
        return f"{message_id}_{safe_name}"
