#!/usr/bin/env python3
"""
Main Discord bot client for archiving
"""

import discord
import asyncio
from typing import List, Optional
import logging

from database.schema import DatabaseManager
from database.operations import DatabaseOperations
from core.archiver import ChannelArchiver
import config

logger = logging.getLogger(__name__)


class DiscordArchiver:
    """
    Discord bot for archiving channel messages
    Coordinates archiving, validation, and media downloads
    """
    
    def __init__(self):
        """Initialize the Discord archiver bot"""
        # Set up Discord intents
        intents = discord.Intents.default()
        intents.message_content = True
        intents.guilds = True
        intents.messages = True
        
        self.client = discord.Client(intents=intents)
        self.client.event(self.on_ready)
        
        # Database
        self.db_manager: Optional[DatabaseManager] = None
        self.db_ops: Optional[DatabaseOperations] = None
        
        # Components
        self.archiver: Optional[ChannelArchiver] = None
        
        # State
        self.channel_ids_to_archive: List[int] = []
    
    def set_channels(self, channel_ids: List[int]):
        """
        Set channels to archive
        
        Args:
            channel_ids: List of Discord channel IDs
        """
        self.channel_ids_to_archive = channel_ids
    
    async def on_ready(self):
        """Handle bot ready event - start archiving"""
        verbose = config.VERBOSE_LOGGING
        
        if verbose:
            logger.info("=" * 80)
            logger.info(f"🤖 Discord Archiver")
            logger.info(f"   Logged in as: {self.client.user} (ID: {self.client.user.id})")
            logger.info("=" * 80)
        else:
            print(f"🔗 Connected as: {self.client.user.name}")
            print()
        
        try:
            # Initialize database
            self._init_database()
            
            # Start archiving
            await self._archive_channels()
            
            # Print final statistics
            self._print_final_stats()
            
        except Exception as e:
            logger.error(f"❌ Fatal error: {e}", exc_info=True)
        finally:
            # Cleanup
            if self.db_manager:
                self.db_manager.close()
            await self.client.close()
    
    def _init_database(self):
        """Initialize database and components"""
        verbose = config.VERBOSE_LOGGING
        
        if verbose:
            logger.info(f"📂 Initializing database: {config.POSTGRES_HOST}:{config.POSTGRES_PORT}/{config.POSTGRES_DATABASE}")
        else:
            print(f"💾 Connecting to database...")
        
        self.db_manager = DatabaseManager(
            host=config.POSTGRES_HOST,
            port=config.POSTGRES_PORT,
            database=config.POSTGRES_DATABASE,
            user=config.POSTGRES_USER,
            password=config.POSTGRES_PASSWORD
        )
        self.db_manager.initialize_schema()
        
        connection = self.db_manager.connect()
        self.db_ops = DatabaseOperations(connection)
        
        self.archiver = ChannelArchiver(self.db_manager, self.db_ops)
        
        if verbose:
            logger.info("✅ Database initialized")
        else:
            # Get quick stats
            stats = self.db_manager.get_stats()
            if stats['total_messages'] > 0:
                print(f"   Database: {stats['total_messages']:,} total messages")
            print()
    
    async def _archive_channels(self):
        """Archive all configured channels"""
        verbose = config.VERBOSE_LOGGING
        
        if not self.channel_ids_to_archive:
            logger.warning("⚠️  No channels configured to archive")
            logger.info("💡 Set CHANNEL_IDS in .env or use --channel argument")
            return
        
        if verbose:
            logger.info(f"🗂️  Archiving {len(self.channel_ids_to_archive)} channel(s)...")
            logger.info("")
        
        # Use async context manager for archiver (manages HTTP session)
        async with self.archiver as archiver:
            for idx, channel_id in enumerate(self.channel_ids_to_archive, 1):
                if verbose:
                    logger.info(f"[{idx}/{len(self.channel_ids_to_archive)}] Fetching channel {channel_id}...")
                
                try:
                    channel = await self.client.fetch_channel(channel_id)
                    
                    if not isinstance(channel, discord.TextChannel):
                        logger.error(f"❌ Channel {channel_id} is not a text channel")
                        continue
                    
                    # Archive the channel (downloads happen inline now)
                    stats = await archiver.archive_channel(
                        channel,
                        resume=config.RESUME_FROM_LAST
                    )
                    
                except discord.NotFound:
                    logger.error(f"❌ Channel {channel_id} not found")
                except discord.Forbidden:
                    logger.error(f"❌ No permission to access channel {channel_id}")
                except Exception as e:
                    logger.error(f"❌ Error archiving channel {channel_id}: {e}", exc_info=True)
    
    def _print_final_stats(self):
        """Print final archiving statistics"""
        verbose = config.VERBOSE_LOGGING
        stats = self.db_manager.get_stats()
        
        if not verbose:
            # Clean final summary
            print()
            print("=" * 70)
            print("🎉 Archiving Complete!")
            print("=" * 70)
            print(f"📊 Total Messages: {stats['total_messages']:,}")
            print(f"📎 Total Attachments: {stats['total_attachments']:,}")
            print(f"💾 Database Size: {stats['db_size_mb']}")
            print("=" * 70)
            return
        
        # Verbose final stats
        logger.info("")
        logger.info("=" * 80)
        logger.info("📊 FINAL STATISTICS")
        logger.info("=" * 80)
        
        logger.info(f"Messages:")
        logger.info(f"  Total: {stats['total_messages']:,}")
        logger.info(f"  Valid: {stats['valid_messages']:,}")
        logger.info(f"  Invalid: {stats['invalid_messages']:,}")
        logger.info(f"  With content: {stats['messages_with_content']:,}")
        logger.info("")
        logger.info(f"Attachments:")
        logger.info(f"  Total: {stats['total_attachments']:,}")
        logger.info(f"  Downloaded: {stats['downloaded_attachments']:,}")
        logger.info(f"  Pending: {stats['total_attachments'] - stats['downloaded_attachments']:,}")
        logger.info("")
        logger.info(f"Database:")
        logger.info(f"  Size: {stats['db_size_mb']}")
        logger.info(f"  Location: {config.POSTGRES_HOST}:{config.POSTGRES_PORT}/{config.POSTGRES_DATABASE}")
        logger.info("")
        logger.info(f"Media:")
        logger.info(f"  Location: {config.MEDIA_PATH}")
        logger.info("=" * 80)
        logger.info("✅ ARCHIVING COMPLETE")
        logger.info("=" * 80)
        
        # Validation report
        logger.info("")
        report = self.db_ops.get_validation_report()
        logger.info(f"📋 Validation Report:")
        logger.info(f"  Validation rate: {report['validation_rate']}%")
        if report['common_errors']:
            logger.info(f"  Common errors:")
            for error_info in report['common_errors'][:5]:
                logger.info(f"    - {error_info['errors']}: {error_info['count']} occurrences")
    
    def run(self):
        """Start the archiver bot"""
        if not config.TOKEN:
            raise RuntimeError("DISCORD_TOKEN not set in .env")
        
        self.client.run(config.TOKEN)
