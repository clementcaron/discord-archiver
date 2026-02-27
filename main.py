from __future__ import annotations

import argparse
import logging
import sys

import environment
from core.bot import DiscordArchiver
from database.schema import DatabaseManager
from database.operations import DatabaseOperations


def setup_logging(level: str = "INFO", verbose: bool = False) -> None:
    """Configure logging with verbosity support"""
    if verbose:
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    else:
        log_format = '%(message)s'
    
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(environment.archive_path() / 'archiver.log')
        ]
    )
    
    if not verbose:
        for logger_name in ['discord', 'discord.http', 'discord.gateway', 'discord.client']:
            logging.getLogger(logger_name).setLevel(logging.ERROR)
        import warnings
        warnings.filterwarnings('ignore', message='.*PyNaCl.*')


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


def show_stats(db_manager: DatabaseManager) -> None:
    """Display database statistics"""
    try:
        db_manager.connect()
    except Exception as e:
        print(f"Cannot connect to database: {e}")
        return
    
    stats = db_manager.get_stats()
    
    print("=" * 60)
    print("DATABASE STATISTICS")
    print("=" * 60)
    print(f"Location: {db_manager.host}/{db_manager.database}")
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
    validation_rate = (stats['valid_messages'] / stats['total_messages'] * 100) if stats['total_messages'] > 0 else 0
    print(f"Validation:")
    print(f"  Rate: {validation_rate:.2f}%")
    print("=" * 60)
    
    db_manager.close()


def main() -> None:
    """Main entry point"""
    args = parse_args()
    
    # Setup logging
    setup_logging(args.log_level, args.verbose)
    logger = logging.getLogger(__name__)
    
    # Update runtime settings
    environment.set_verbose_logging(args.verbose)
    
    # Initialize Database
    db_config = environment.postgres_config()
    db_manager = DatabaseManager(**db_config)
    
    # Show stats and exit
    if args.stats:
        show_stats(db_manager)
        return
    
    # Ensure directories exist
    environment.ensure_directories()
    
    # Get channel IDs
    channel_ids = args.channel or environment.channel_ids()
    
    if not channel_ids:
        logger.error("No channels specified.")
        logger.info("Add CHANNEL_IDS to .env or use --channel argument")
        sys.exit(1)
        
    # Initialize operations
    connection = db_manager.connect()
    db_ops = DatabaseOperations(connection)
    
    # Clean startup message
    if not args.verbose:
        print(f"Discord Archiver")
        print(f"  Channels : {len(channel_ids)}")
        print(f"  Database : {db_manager.host}/{db_manager.database}")
        print(f"  Media    : {environment.media_path()}")
        print()
    
    # Start bot
    bot = DiscordArchiver(db_manager, db_ops)
    bot.set_channels(channel_ids)
    bot.run(environment.discord_token())


if __name__ == "__main__":
    main()

