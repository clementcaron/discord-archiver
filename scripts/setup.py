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
    print("Discord Archiver - Database Setup")
    print("=" * 60)
    print()
    
    # Import environment and database modules
    import environment
    from database.schema import DatabaseManager
    
    db_type = environment.db_type()
    
    # Create database manager
    try:
        if db_type == 'postgres':
            db_config = environment.postgres_config()
            db_manager = DatabaseManager(db_type='postgres', **db_config)
            logger.info(f"Connecting to PostgreSQL: {db_manager.host}:{db_manager.port}/{db_manager.database}")
        else:
            db_manager = DatabaseManager(db_type='sqlite')
            logger.info(f"Initializing SQLite database: {environment.sqlite_path()}")
            
        db_manager.connect()
        logger.info("✓ Connected successfully")
    except Exception as e:
        logger.error(f"✗ Connection failed: {e}")
        if db_type == 'postgres':
            logger.error("\nTroubleshooting:")
            logger.error("1. Check PostgreSQL is running")
            logger.error("2. Verify database exists: psql -U postgres -c 'CREATE DATABASE discord_archive;'")
            logger.error("3. Check credentials in .env file")
        sys.exit(1)
    
    # Initialize schema
    try:
        logger.info(f"Creating {db_type} schema...")
        db_manager.initialize_schema()
        logger.info("✓ Schema created successfully")
    except Exception as e:
        logger.error(f"✗ Schema creation failed: {e}")
        sys.exit(1)
    
    # Verify tables were created
    try:
        conn = db_manager.connect()
        cursor = conn.cursor()
        
        if db_type == 'postgres':
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                ORDER BY table_name
            """)
        else:
            cursor.execute("""
                SELECT name as table_name 
                FROM sqlite_master 
                WHERE type='table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
            """)
            
        tables = cursor.fetchall()
        cursor.close()
        
        logger.info(f"✓ Created {len(tables)} tables:")
        for table in tables:
            name = table['table_name'] if hasattr(table, 'keys') else table[0]
            logger.info(f"  - {name}")
    except Exception as e:
        logger.error(f"✗ Table verification failed: {e}")
        sys.exit(1)
    finally:
        db_manager.close()
    
    # Success message
    print()
    print("=" * 60)
    print(f"✓ {db_type.capitalize()} setup completed successfully!")
    print("=" * 60)
    print()
    print("Next steps:")
    print("1. Verify configuration in .env:")
    print("   - DISCORD_TOKEN")
    print("   - CHANNEL_IDS")
    print(f"   - DB_TYPE (current: {db_type})")
    print()
    print("2. Start archiving:")
    print("   python3 main.py")
    print()
    print("3. Query your data:")
    print("   python3 main.py --stats")
    print()


if __name__ == "__main__":
    main()
