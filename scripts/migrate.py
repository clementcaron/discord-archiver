#!/usr/bin/env python3
"""
Database Migration Script for Discord Archiver
==============================================

Migrates data between PostgreSQL and SQLite backends.
Ensures data integrity during transition.

Usage:
    # Migrate from Postgres to SQLite (default)
    python3 scripts/migrate.py --from postgres --to sqlite
    
    # Migrate from SQLite to Postgres
    python3 scripts/migrate.py --from sqlite --to postgres
"""

from __future__ import annotations

import sys
import logging
import argparse
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
import os

# Add parent directory to path
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import environment
from database.schema import DatabaseManager
from database.operations import DatabaseOperations

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

BATCH_SIZE = 1000


class DatabaseMigrator:
    """Handles data migration between database backends."""
    
    def __init__(self, source_type: str, dest_type: str):
        self.source_type = source_type
        self.dest_type = dest_type
        
        # Configure source
        if source_type == 'postgres':
            src_config = environment.postgres_config()
            self.source_manager = DatabaseManager(db_type='postgres', **src_config)
        else:
            self.source_manager = DatabaseManager(db_type='sqlite')
            
        # Configure destination
        if dest_type == 'postgres':
            dest_config = environment.postgres_config()
            self.dest_manager = DatabaseManager(db_type='postgres', **dest_config)
        else:
            self.dest_manager = DatabaseManager(db_type='sqlite')

    def migrate(self) -> bool:
        """Execute the migration process."""
        print("=" * 60)
        print(f"Migrating: {self.source_type} -> {self.dest_type}")
        print("=" * 60)
        
        try:
            # 1. Connect and Verify
            logger.info("Connecting to source...")
            src_conn = self.source_manager.connect()
            logger.info("Connecting to destination...")
            dest_conn = self.dest_manager.connect()
            
            # 2. Initialize Schema on destination
            logger.info("Initializing destination schema...")
            self.dest_manager.initialize_schema()
            
            # 3. Migrate Progress (Metadata)
            self._migrate_table(src_conn, dest_conn, 'archive_progress', ['channel_id'])
            
            # 4. Migrate Messages
            self._migrate_table(src_conn, dest_conn, 'messages', ['id'])
            
            # 5. Migrate Attachments
            self._migrate_table(src_conn, dest_conn, 'attachments', ['id'])
            
            # 6. Final Statistics & Verification
            print("\n" + "=" * 60)
            print("MIGRATION COMPLETE - VERIFICATION")
            print("=" * 60)
            
            src_stats = self.source_manager.get_stats()
            dest_stats = self.dest_manager.get_stats()
            
            print(f"Messages:    Source: {src_stats['total_messages']:,} | Dest: {dest_stats['total_messages']:,}")
            print(f"Attachments: Source: {src_stats['total_attachments']:,} | Dest: {dest_stats['total_attachments']:,}")
            
            if src_stats['total_messages'] == dest_stats['total_messages']:
                print("\n✓ Verification successful!")
                return True
            else:
                logger.warning("✗ Row count mismatch! Verify logs for errors.")
                return False
                
        except Exception as e:
            logger.error(f"Migration failed: {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            self.source_manager.close()
            self.dest_manager.close()

    def _migrate_table(self, src_conn, dest_conn, table_name: str, pks: List[str]):
        """Stream data from source table to destination table."""
        src_cursor = src_conn.cursor()
        dest_cursor = dest_conn.cursor()
        
        # Get count
        src_cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
        total = src_cursor.fetchone()
        count = total[0] if isinstance(total, tuple) else total[list(total.keys())[0]]
        
        logger.info(f"Migrating {table_name}: {count:,} rows...")
        
        # Fetch columns
        src_cursor.execute(f"SELECT * FROM {table_name} LIMIT 0")
        if self.source_type == 'postgres':
            columns = [desc[0] for desc in src_cursor.description]
        else:
            columns = [desc[0] for desc in src_cursor.description]
            
        # Prepare insert query
        placeholders = []
        if self.dest_type == 'postgres':
            for col in columns:
                placeholders.append(f"%({col})s")
        else:
            for col in columns:
                placeholders.append(f":{col}")
        
        insert_query = f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({', '.join(placeholders)}) ON CONFLICT ({', '.join(pks)}) DO NOTHING"
        
        # Stream in batches
        src_cursor.execute(f"SELECT * FROM {table_name}")
        processed = 0
        
        while True:
            rows = src_cursor.fetchmany(BATCH_SIZE)
            if not rows:
                break
                
            # Convert rows to list of dicts if they aren't
            dicts = []
            for row in rows:
                if hasattr(row, 'keys'):
                    dicts.append(dict(row))
                else:
                    # Tuple -> Dict
                    dicts.append(dict(zip(columns, row)))
            
            try:
                dest_cursor.executemany(insert_query, dicts)
                dest_conn.commit()
                processed += len(rows)
                if processed % (BATCH_SIZE * 5) == 0 or processed == count:
                    print(f"  Progress: {processed:,}/{count:,} ({(processed/count*100):.1f}%)", end='\r')
            except Exception as e:
                dest_conn.rollback()
                logger.error(f"Error in batch for {table_name}: {e}")
                # Log first failure for debugging
                if dicts:
                    logger.debug(f"Sample data: {dicts[0]}")
                raise
        
        print(f"  ✓ {table_name} migrated: {processed:,} rows")
        src_cursor.close()
        dest_cursor.close()


def main():
    parser = argparse.ArgumentParser(description="Migrate Discord Archiver data")
    parser.add_argument("--from", dest="source", choices=["postgres", "sqlite"], default="postgres", help="Source database type")
    parser.add_argument("--to", dest="dest", choices=["postgres", "sqlite"], default="sqlite", help="Destination database type")
    
    args = parser.parse_args()
    
    if args.source == args.dest:
        print(f"Error: Source and destination are both {args.source}")
        sys.exit(1)
        
    migrator = DatabaseMigrator(args.source, args.dest)
    success = migrator.migrate()
    
    if success:
        print("\nMigration finished successfully.")
        if args.dest == 'sqlite':
            print(f"New SQLite database created at: {environment.sqlite_path()}")
            print("To use it, ensure DB_TYPE=sqlite is set in your .env file.")
    else:
        print("\nMigration encountered errors. Check logs.")
        sys.exit(1)


if __name__ == "__main__":
    import os
    main()
