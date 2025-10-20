#!/usr/bin/env python3
"""
Discord Channel Archiver
=========================

Archives Discord channel messages with validation and media downloads.
Designed for RAG (Retrieval-Augmented Generation) systems with PostgreSQL export.

Features:
- Archives all messages from specified channels
- Downloads and stores media attachments locally
- Thread and reply chain support
- Data validation for RAG quality
- Resume capability for large archives
- PostgreSQL-compatible database schema

Quick Setup:
1. Copy .env.example to .env
2. Add your DISCORD_TOKEN
3. Add CHANNEL_IDS (comma-separated)
4. Run: python main.py

For detailed setup, see README.md
"""

import argparse
import logging
import sys
from pathlib import Path

import config
from core.bot import DiscordArchiver


def setup_logging(level: str = "INFO", verbose: bool = False):
    """Configure logging with verbosity support"""
    # Set format based on verbosity
    if verbose:
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    else:
        # Simplified format for normal mode
        log_format = '%(message)s'
    
    # Configure logging
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(config.ARCHIVE_PATH / 'archiver.log')
        ]
    )
    
    # Disable discord.py verbose logging unless in verbose mode
    if not verbose:
        logging.getLogger('discord').setLevel(logging.WARNING)
        logging.getLogger('discord.http').setLevel(logging.WARNING)
        logging.getLogger('discord.gateway').setLevel(logging.WARNING)


def parse_args():
    """Parse command-line arguments"""
    parser = argparse.ArgumentParser(
        description='Archive Discord channel messages with media downloads',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Archive channels from .env configuration
  python main.py

  # Archive specific channels (override .env)
  python main.py --channel 123456789 987654321

  # Debug mode with verbose logging
  python main.py --log-level DEBUG

  # Show database statistics only
  python main.py --stats
        """
    )
    
    parser.add_argument(
        '--channel',
        nargs='+',
        type=int,
        metavar='CHANNEL_ID',
        help='Channel ID(s) to archive (overrides .env CHANNEL_IDS)'
    )
    
    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        default='INFO',
        help='Logging level (default: INFO)'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging with timestamps and debug info'
    )
    
    parser.add_argument(
        '--stats',
        action='store_true',
        help='Show database statistics and exit'
    )
    
    parser.add_argument(
        '--no-resume',
        action='store_true',
        help='Start from beginning (ignore previous progress)'
    )
    
    return parser.parse_args()


def show_stats():
    """Display database statistics"""
    from database.schema import DatabaseManager
    
    # Create database manager with PostgreSQL connection
    db_manager = DatabaseManager(
        host=config.POSTGRES_HOST,
        port=config.POSTGRES_PORT,
        database=config.POSTGRES_DATABASE,
        user=config.POSTGRES_USER,
        password=config.POSTGRES_PASSWORD
    )
    
    try:
        db_manager.connect()
    except Exception as e:
        print(f"❌ Cannot connect to PostgreSQL database: {e}")
        print("💡 Run 'python3 setup.py' first to create the database")
        return
    
    stats = db_manager.get_stats()
    
    print("=" * 60)
    print("📊 DATABASE STATISTICS")
    print("=" * 60)
    print(f"Location: {config.POSTGRES_HOST}:{config.POSTGRES_PORT}/{config.POSTGRES_DATABASE}")
    print(f"Size: {stats['db_size_mb']}")
    print()
    print(f"Messages:")
    print(f"  Total: {stats['total_messages']:,}")
    print(f"  Valid: {stats['valid_messages']:,}")
    print(f"  Invalid: {stats['invalid_messages']:,}")
    print(f"  With content: {stats['messages_with_content']:,}")
    print()
    print(f"Attachments:")
    print(f"  Messages with attachments: {stats['messages_with_attachments']:,}")
    print(f"  Total attachments: {stats['total_attachments']:,}")
    print(f"  Downloaded: {stats['downloaded_attachments']:,}")
    print()
    print(f"Validation:")
    validation_rate = (stats['valid_messages'] / stats['total_messages'] * 100) if stats['total_messages'] > 0 else 0
    print(f"  Rate: {validation_rate:.2f}%")
    print("=" * 60)
    
    db_manager.close()


def main():
    """Main entry point"""
    args = parse_args()
    
    # Setup logging with verbosity support
    setup_logging(args.log_level, args.verbose)
    logger = logging.getLogger(__name__)
    
    # Store verbose flag globally for other modules to access
    config.VERBOSE_LOGGING = args.verbose
    
    # Show stats and exit
    if args.stats:
        show_stats()
        return
    
    # Get channel IDs
    channel_ids = config.get_channel_ids_from_args(args.channel)
    
    if not channel_ids:
        logger.error("❌ No channels specified!")
        logger.info("💡 Add CHANNEL_IDS to .env or use --channel argument")
        logger.info("   Example: python main.py --channel 123456789")
        sys.exit(1)
    
    # Override resume setting if requested
    if args.no_resume:
        config.RESUME_FROM_LAST = False
        logger.info("🔄 Resume disabled - starting from beginning")
    
    # Clean startup message (non-verbose mode)
    if not args.verbose:
        print("=" * 70)
        print("🤖 Discord Archiver")
        print("=" * 70)
        print(f"📋 Channels: {len(channel_ids)}")
        print(f"💾 Database: {config.POSTGRES_HOST}/{config.POSTGRES_DATABASE}")
        print(f"📁 Media: {config.MEDIA_PATH}")
        print("=" * 70)
        print()
    else:
        # Verbose startup
        logger.info(f"🚀 Starting Discord Archiver")
        logger.info(f"📋 Channels to archive: {len(channel_ids)}")
        logger.info(f"💾 Database: {config.POSTGRES_HOST}:{config.POSTGRES_PORT}/{config.POSTGRES_DATABASE}")
        logger.info(f"📁 Media: {config.MEDIA_PATH}")
        logger.info("")
    
    archiver = DiscordArchiver()
    archiver.set_channels(channel_ids)
    archiver.run()


if __name__ == "__main__":
    main()
