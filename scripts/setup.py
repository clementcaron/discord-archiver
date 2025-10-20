#!/usr/bin/env python3
"""
PostgreSQL Setup Script
=======================

Creates PostgreSQL database and initializes schema for Discord archiver.

This script:
1. Reads database credentials from .env file
2. Creates database schema (messages, attachments, archive_progress)
3. Creates performance indexes including full-text search
4. Verifies setup was successful

Usage:
    python3 scripts/setup.py

Prerequisites:
    - PostgreSQL server running
    - Database and user already created (see README.md)
    - .env file configured with PostgreSQL credentials
"""

import sys
from pathlib import Path
import logging
from dotenv import load_dotenv

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """
    Main setup function.
    
    Loads configuration and initializes database schema.
    """
    print("=" * 60)
    print("Discord Archiver - PostgreSQL Setup")
    print("=" * 60)
    print()
    
    # Load environment variables
    load_dotenv()
    
    # Import config and database modules
    try:
        import config
        from database.schema import DatabaseManager
    except Exception as e:
        logger.error(f"Failed to import modules: {e}")
        logger.error("Make sure .env file exists and contains PostgreSQL credentials")
        sys.exit(1)
    
    # Create database manager
    try:
        db_manager = DatabaseManager(
            host=config.POSTGRES_HOST,
            port=config.POSTGRES_PORT,
            database=config.POSTGRES_DATABASE,
            user=config.POSTGRES_USER,
            password=config.POSTGRES_PASSWORD
        )
    except Exception as e:
        logger.error(f"Failed to create database manager: {e}")
        sys.exit(1)
    
    # Connect to database
    try:
        logger.info(f"Connecting to PostgreSQL: {config.POSTGRES_HOST}:{config.POSTGRES_PORT}/{config.POSTGRES_DATABASE}")
        db_manager.connect()
        logger.info("✓ Connected successfully")
    except Exception as e:
        logger.error(f"✗ Connection failed: {e}")
        logger.error("\nTroubleshooting:")
        logger.error("1. Check PostgreSQL is running: sudo systemctl status postgresql")
        logger.error("2. Verify database exists: psql -U postgres -l")
        logger.error("3. Check credentials in .env file")
        sys.exit(1)
    
    # Initialize schema
    try:
        logger.info("Creating database schema...")
        db_manager.initialize_schema()
        logger.info("✓ Schema created successfully")
    except Exception as e:
        logger.error(f"✗ Schema creation failed: {e}")
        sys.exit(1)
    
    # Verify tables were created
    try:
        conn = db_manager.connect()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
            ORDER BY table_name
        """)
        tables = cursor.fetchall()
        cursor.close()
        
        logger.info(f"✓ Created {len(tables)} tables:")
        for table in tables:
            table_name = table[0] if isinstance(table, (list, tuple)) else table['table_name']
            logger.info(f"  - {table_name}")
    except Exception as e:
        logger.error(f"✗ Table verification failed: {e}")
        sys.exit(1)
    finally:
        db_manager.close()
    
    # Success message
    print()
    print("=" * 60)
    print("✓ PostgreSQL setup completed successfully!")
    print("=" * 60)
    print()
    print("Next steps:")
    print("1. Verify configuration in .env:")
    print("   - DISCORD_TOKEN")
    print("   - CHANNEL_IDS")
    print()
    print("2. Start archiving:")
    print("   python3 main.py")
    print()
    print("3. Query your data:")
    print("   python3 query.py --stats")
    print()


if __name__ == "__main__":
    main()
