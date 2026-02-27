#!/usr/bin/env python3
"""
Setup Script for Discord Archiver
=================================

Initializes configuration and database schema.

Usage:
    python3 scripts/setup.py [--interactive]
"""

import sys
import argparse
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


def run_wizard():
    """Interactive wizard to create or update .env file."""
    print("\n" + "=" * 60)
    print("       Discord Archiver - Configuration Wizard       ")
    print("=" * 60)
    print("Press Enter to keep current/default value.\n")

    env_path = Path(".env")
    example_path = Path(".env.example")
    
    current_vars = {}
    if env_path.exists():
        with open(env_path, "r") as f:
            for line in f:
                if "=" in line and not line.startswith("#"):
                    parts = line.strip().split("=", 1)
                    if len(parts) == 2:
                        k, v = parts
                        current_vars[k] = v

    # 1. Discord Token
    token = input(f"Discord Bot Token [{current_vars.get('DISCORD_TOKEN', 'None')}]: ").strip()
    if token:
        current_vars['DISCORD_TOKEN'] = token

    # 2. Channel IDs
    channels = input(f"Channel IDs (comma separated) [{current_vars.get('CHANNEL_IDS', 'None')}]: ").strip()
    if channels:
        current_vars['CHANNEL_IDS'] = channels

    # 3. DB Type
    db_choice = input(f"Database Type (sqlite/postgres) [{current_vars.get('DB_TYPE', 'sqlite')}]: ").strip().lower()
    if not db_choice:
        db_choice = current_vars.get('DB_TYPE', 'sqlite')
    current_vars['DB_TYPE'] = db_choice

    # Build new .env content
    template = ""
    if example_path.exists():
        template = example_path.read_text()
    
    new_content = []
    processed_keys = set()
    
    if template:
        for line in template.splitlines():
            if "=" in line and not line.startswith("#"):
                key = line.split("=")[0].strip()
                if key in current_vars:
                    new_content.append(f"{key}={current_vars[key]}")
                    processed_keys.add(key)
                    continue
            new_content.append(line)
    
    # Add any keys that weren't in the template
    for key, val in current_vars.items():
        if key not in processed_keys:
            new_content.append(f"{key}={val}")

    env_path.write_text("\n".join(new_content) + "\n")
    print(f"\n✓ Configuration saved to {env_path}")


def main():
    parser = argparse.ArgumentParser(description="Discord Archiver Setup")
    parser.add_argument("--interactive", action="store_true", help="Run interactive configuration wizard")
    args = parser.parse_args()

    if args.interactive or not Path(".env").exists():
        run_wizard()

    print("\n" + "=" * 60)
    print("Discord Archiver - Database Initialization")
    print("=" * 60)
    
    # Import environment and database modules after wizard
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
        sys.exit(1)
    
    # Initialize schema
    try:
        logger.info(f"Creating {db_type} schema...")
        db_manager.initialize_schema()
        logger.info("✓ Schema created successfully")
    except Exception as e:
        logger.error(f"✗ Schema creation failed: {e}")
        sys.exit(1)
    
    # Table verification
    try:
        conn = db_manager.connect()
        cursor = conn.cursor()
        
        if db_type == 'postgres':
            cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
        else:
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
            
        tables = cursor.fetchall()
        logger.info(f"✓ Verified {len(tables)} tables exist.")
        cursor.close()
    except Exception as e:
        logger.warning(f"! Could not verify tables: {e}")
    finally:
        db_manager.close()
    
    print("\n" + "=" * 60)
    print(f"✓ {db_type.capitalize()} setup completed successfully!")
    print("=" * 60)
    print("\nYour archive is ready. Start it with:")
    print("  python3 main.py")
    print()


if __name__ == "__main__":
    main()
