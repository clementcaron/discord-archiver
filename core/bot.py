from __future__ import annotations

import logging
from typing import List, Optional

import discord

import environment
from database.schema import DatabaseManager
from database.operations import DatabaseOperations
from core.archiver import ChannelArchiver

logger = logging.getLogger(__name__)


class DiscordArchiver:
    """
    Discord bot for archiving channel messages
    Coordinates archiving, validation, and media downloads
    """
    
    def __init__(self, db_manager: DatabaseManager, db_ops: DatabaseOperations):
        """
        Initialize the Discord archiver bot
        
        Args:
            db_manager: Database manager instance
            db_ops: Database operations instance
        """
        # Set up Discord intents
        intents = discord.Intents.default()
        intents.message_content = True
        intents.guilds = True
        intents.messages = True
        
        self.client = discord.Client(intents=intents)
        self.client.event(self.on_ready)
        
        # Dependencies
        self.db_manager = db_manager
        self.db_ops = db_ops
        
        # State
        self.channel_ids_to_archive: List[int] = []
    
    def set_channels(self, channel_ids: List[int]) -> None:
        """Set channels to archive"""
        self.channel_ids_to_archive = channel_ids
    
    async def on_ready(self) -> None:
        """Handle bot ready event - start archiving"""
        verbose = environment.is_verbose_logging()
        
        if verbose:
            logger.info("=" * 80)
            logger.info("Discord Archiver")
            logger.info(f"  Logged in as: {self.client.user} (ID: {self.client.user.id})")
            logger.info("=" * 80)
        else:
            print(f"Connected as: {self.client.user.name}")
            print()
        
        try:
            # Initialize schema
            self.db_manager.initialize_schema()
            
            # Start archiving
            await self._archive_channels()
            
            # Print final statistics
            self._print_final_stats()
            
        except Exception as e:
            logger.error(f"Fatal error: {e}", exc_info=True)
        finally:
            self.db_manager.close()
            await self.client.close()
    
    async def _archive_channels(self) -> None:
        """Archive all configured channels"""
        verbose = environment.is_verbose_logging()
        
        if not self.channel_ids_to_archive:
            logger.warning("No channels configured to archive")
            return
        
        if verbose:
            logger.info(f"Archiving {len(self.channel_ids_to_archive)} channel(s)...")
            logger.info("")
        
        # Use async context manager for archiver (manages downloader session)
        async with ChannelArchiver(self.db_manager, self.db_ops) as archiver:
            for idx, channel_id in enumerate(self.channel_ids_to_archive, 1):
                if verbose:
                    logger.info(f"[{idx}/{len(self.channel_ids_to_archive)}] Fetching channel {channel_id}...")
                
                try:
                    channel = await self.client.fetch_channel(channel_id)
                    
                    if not isinstance(channel, discord.TextChannel):
                        logger.error(f"Channel {channel_id} is not a text channel")
                        continue
                    
                    await archiver.archive_channel(
                        channel,
                        resume=environment.resume_from_last()
                    )
                    
                except discord.NotFound:
                    logger.error(f"Channel {channel_id} not found")
                except discord.Forbidden:
                    logger.error(f"No permission to access channel {channel_id}")
                except Exception as e:
                    logger.error(f"Error archiving channel {channel_id}: {e}", exc_info=True)
    
    def _print_final_stats(self) -> None:
        """Print final archiving statistics"""
        verbose = environment.is_verbose_logging()
        stats = self.db_manager.get_stats()
        
        if not verbose:
            print()
            print(f"Done.  {stats['total_messages']:,} messages  |  {stats['total_attachments']:,} attachments  |  {stats['db_size_mb']}")
            return
        
        logger.info("")
        logger.info("=" * 80)
        logger.info("FINAL STATISTICS")
        logger.info("=" * 80)
        
        logger.info(f"Messages:")
        logger.info(f"  Total: {stats['total_messages']:,}")
        logger.info(f"  Valid: {stats['valid_messages']:,}")
        logger.info(f"  Invalid: {stats['invalid_messages']:,}")
        logger.info("")
        logger.info(f"Attachments:")
        logger.info(f"  Total: {stats['total_attachments']:,}")
        logger.info(f"  Downloaded: {stats['downloaded_attachments']:,}")
        logger.info("")
        logger.info(f"Database:")
        logger.info(f"  Size: {stats['db_size_mb']}")
        logger.info(f"  Location: {self.db_manager.host}/{self.db_manager.database}")
        logger.info("=" * 80)
        logger.info("ARCHIVING COMPLETE")
        logger.info("=" * 80)
        
        report = self.db_ops.get_validation_report()
        logger.info(f"Validation Report:")
        logger.info(f"  Validation rate: {report['validation_rate']}%")
    
    def run(self, token: str) -> None:
        """Start the archiver bot"""
        self.client.run(token)

