from __future__ import annotations

import logging
import sqlite3
import os
from typing import Optional, Dict, Any, Union
from pathlib import Path

# Optional dependency
try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    from psycopg2 import sql
    HAS_POSTGRES = True
except ImportError:
    HAS_POSTGRES = False

import environment

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages database connections and schema initialization for multiple backends."""
    
    def __init__(self, db_type: Optional[str] = None, **kwargs) -> None:
        """Initialize database manager with configuration."""
        self.db_type = db_type.lower() if db_type else environment.db_type()
        self.config = kwargs
        self.connection: Optional[Union[sqlite3.Connection, Any]] = None
        
        # Postgres specifics from kwargs
        self.host = kwargs.get('host')
        self.port = kwargs.get('port')
        self.database = kwargs.get('database')
        self.user = kwargs.get('user')
        self.password = kwargs.get('password')
        
        # SQLite specifics
        self.sqlite_path = environment.sqlite_path()

    def _create_postgres_database_if_not_exists(self) -> None:
        """Create the target Postgres database if it doesn't already exist."""
        if not HAS_POSTGRES:
            return
            
        try:
            temp_conn = psycopg2.connect(
                host=self.host,
                port=self.port,
                database='postgres',
                user=self.user,
                password=self.password
            )
            temp_conn.autocommit = True
            cursor = temp_conn.cursor()
            
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (self.database,))
            exists = cursor.fetchone()
            
            if not exists:
                logger.info(f"Database '{self.database}' not found. Creating...")
                cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.database)))
                logger.info(f"Database '{self.database}' created successfully.")
            
            cursor.close()
            temp_conn.close()
        except Exception as e:
            logger.error(f"Error checking/creating Postgres database: {e}")

    def connect(self) -> Union[sqlite3.Connection, Any]:
        """Create and return database connection based on configured backend."""
        if self.connection is not None:
            # Check if connection is still alive (sqlite doesn't have .closed)
            try:
                if self.db_type == 'postgres':
                    if self.connection.closed:
                        self.connection = None
                else:
                    # For SQLite, we just assume it's okay unless we get an error
                    pass
            except Exception:
                self.connection = None

        if self.connection is None:
            if self.db_type == 'postgres':
                if not HAS_POSTGRES:
                    raise ImportError("psycopg2 is required for PostgreSQL support. Install with 'pip install psycopg2-binary'")
                
                try:
                    self.connection = psycopg2.connect(
                        host=self.host,
                        port=self.port,
                        database=self.database,
                        user=self.user,
                        password=self.password,
                        cursor_factory=RealDictCursor
                    )
                except psycopg2.OperationalError as e:
                    if "does not exist" in str(e).lower():
                        self._create_postgres_database_if_not_exists()
                        self.connection = psycopg2.connect(
                            host=self.host,
                            port=self.port,
                            database=self.database,
                            user=self.user,
                            password=self.password,
                            cursor_factory=RealDictCursor
                        )
                    else:
                        raise
                self.connection.autocommit = False
            else:
                # SQLite
                self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
                self.connection = sqlite3.connect(self.sqlite_path)
                # Make it behave like RealDictCursor
                self.connection.row_factory = sqlite3.Row
                self.connection.execute("PRAGMA foreign_keys = ON")
                
        return self.connection

    def close(self) -> None:
        """Close database connection if open."""
        if self.connection:
            self.connection.close()
            self.connection = None
    
    def initialize_schema(self) -> None:
        """Create database schema if it doesn't exist."""
        conn = self.connect()
        cursor = conn.cursor()
        
        # Use INTEGER PRIMARY KEY for SQLite auto-increment
        id_type = "BIGINT" if self.db_type == 'postgres' else "INTEGER"
        pk_type = "SERIAL PRIMARY KEY" if self.db_type == 'postgres' else "INTEGER PRIMARY KEY AUTOINCREMENT"
        tz_type = "TIMESTAMP WITH TIME ZONE" if self.db_type == 'postgres' else "DATETIME"
        bool_default = "FALSE" if self.db_type == 'postgres' else "0"
        bool_type = "BOOLEAN" if self.db_type == 'postgres' else "INTEGER"

        try:
            # Create messages table
            cursor.execute(f"""
                CREATE TABLE IF NOT EXISTS messages (
                    id {id_type} PRIMARY KEY,
                    channel_id {id_type} NOT NULL,
                    channel_name TEXT,
                    guild_id {id_type},
                    guild_name TEXT,
                    author_id {id_type} NOT NULL,
                    author_name TEXT,
                    author_display_name TEXT,
                    content TEXT,
                    content_length INTEGER,
                    has_media {bool_type} DEFAULT {bool_default},
                    has_links {bool_type} DEFAULT {bool_default},
                    timestamp {tz_type} NOT NULL,
                    edited_timestamp {tz_type},
                    thread_id {id_type},
                    thread_name TEXT,
                    is_thread_starter {bool_type} DEFAULT {bool_default},
                    reference_message_id {id_type},
                    reference_channel_id {id_type},
                    reaction_count INTEGER DEFAULT 0,
                    is_pinned {bool_type} DEFAULT {bool_default},
                    is_valid {bool_type} DEFAULT TRUE,
                    validation_errors TEXT,
                    archived_at {tz_type} DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create attachments table
            cursor.execute(f"""
                CREATE TABLE IF NOT EXISTS attachments (
                    id {pk_type},
                    message_id {id_type} NOT NULL,
                    filename TEXT NOT NULL,
                    original_url TEXT NOT NULL,
                    local_path TEXT,
                    content_type TEXT,
                    file_extension TEXT,
                    size_bytes {id_type},
                    width INTEGER,
                    height INTEGER,
                    downloaded {bool_type} DEFAULT {bool_default},
                    download_error TEXT,
                    checksum TEXT,
                    FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE
                )
            """)
            
            # Create archive_progress table
            cursor.execute(f"""
                CREATE TABLE IF NOT EXISTS archive_progress (
                    channel_id {id_type} PRIMARY KEY,
                    channel_name TEXT,
                    guild_name TEXT,
                    oldest_message_id {id_type},
                    newest_message_id {id_type},
                    total_messages INTEGER DEFAULT 0,
                    valid_messages INTEGER DEFAULT 0,
                    invalid_messages INTEGER DEFAULT 0,
                    total_attachments INTEGER DEFAULT 0,
                    downloaded_attachments INTEGER DEFAULT 0,
                    started_at {tz_type},
                    completed_at {tz_type},
                    status TEXT DEFAULT 'pending',
                    error_message TEXT
                )
            """)
            
            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_channel ON messages(channel_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_author ON messages(author_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(timestamp DESC)")
            
            if self.db_type == 'postgres':
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id) WHERE thread_id IS NOT NULL")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_content ON messages USING gin(to_tsvector('english', content))")
            else:
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id)")
                # SQLite FTS could be added here separately if needed
            
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_attachments_message ON attachments(message_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_attachments_downloaded ON attachments(downloaded)")
            
            conn.commit()
            logger.info(f"{self.db_type.capitalize()} schema initialized successfully")
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Error initializing {self.db_type} schema: {e}")
            raise
        finally:
            cursor.close()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics."""
        conn = self.connect()
        cursor = conn.cursor()
        
        # SQLite uses CASE WHEN instead of FILTER for older versions (pre 3.30)
        # but 100MB suggests a modern environment. Let's use CASE for max compatibility.
        # Actually Pydantic/Python 3.12 implies modern SQLite.
        
        try:
            # Get message statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_messages,
                    SUM(CASE WHEN is_valid THEN 1 ELSE 0 END) as valid_messages,
                    SUM(CASE WHEN NOT is_valid THEN 1 ELSE 0 END) as invalid_messages,
                    SUM(CASE WHEN content IS NOT NULL AND content != '' THEN 1 ELSE 0 END) as messages_with_content,
                    SUM(CASE WHEN has_media THEN 1 ELSE 0 END) as messages_with_attachments
                FROM messages
            """)
            msg_batch = cursor.fetchone()
            msg_stats = dict(msg_batch) if msg_batch else {}
            
            # Get attachment statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_attachments,
                    SUM(CASE WHEN downloaded THEN 1 ELSE 0 END) as downloaded_attachments
                FROM attachments
            """)
            att_batch = cursor.fetchone()
            att_stats = dict(att_batch) if att_batch else {}
            
            # Get database size
            db_size = "Unknown"
            if self.db_type == 'postgres':
                cursor.execute("SELECT pg_size_pretty(pg_database_size(%s)) as db_size", (self.database,))
                size_res = cursor.fetchone()
                db_size = size_res['db_size'] if size_res else "Unknown"
            else:
                if self.sqlite_path.exists():
                    size_bytes = self.sqlite_path.stat().st_size
                    for unit in ['bytes', 'KB', 'MB', 'GB']:
                        if size_bytes < 1024:
                            db_size = f"{size_bytes:.2f} {unit}"
                            break
                        size_bytes /= 1024
            
            return {
                'total_messages': msg_stats.get('total_messages') or 0,
                'valid_messages': msg_stats.get('valid_messages') or 0,
                'invalid_messages': msg_stats.get('invalid_messages') or 0,
                'messages_with_content': msg_stats.get('messages_with_content') or 0,
                'messages_with_attachments': msg_stats.get('messages_with_attachments') or 0,
                'total_attachments': att_stats.get('total_attachments') or 0,
                'downloaded_attachments': att_stats.get('downloaded_attachments') or 0,
                'db_size_mb': db_size
            }
        finally:
            cursor.close()

