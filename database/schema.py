"""
PostgreSQL Database Schema
==========================

Defines the database structure for Discord message archiving.
Optimized for RAG (Retrieval-Augmented Generation) systems with full-text search.
"""

import psycopg2
from psycopg2.extras import RealDictCursor
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages PostgreSQL database connections and schema initialization."""
    
    def __init__(self, host: str, port: int, database: str, user: str, password: str):
        """Initialize database manager with connection parameters."""
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self.connection: Optional[psycopg2.extensions.connection] = None
        
    def _create_database_if_not_exists(self):
        """Create the target database if it doesn't already exist."""
        try:
            # Connect to default 'postgres' database to check/create the target database
            temp_conn = psycopg2.connect(
                host=self.host,
                port=self.port,
                database='postgres',
                user=self.user,
                password=self.password
            )
            temp_conn.autocommit = True
            cursor = temp_conn.cursor()
            
            # Check if database exists
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (self.database,))
            exists = cursor.fetchone()
            
            if not exists:
                logger.info(f"Database '{self.database}' not found. Creating...")
                # We can't use parameters for CREATE DATABASE name
                from psycopg2 import sql
                cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.database)))
                logger.info(f"Database '{self.database}' created successfully.")
            
            cursor.close()
            temp_conn.close()
        except Exception as e:
            logger.error(f"Error checking/creating database: {e}")
            # If we fail here, the next connect() might still work if the DB exists
            # but we don't have permissions to 'postgres' DB.

    def connect(self) -> psycopg2.extensions.connection:
        """Create and return database connection."""
        if self.connection is None or self.connection.closed:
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
                # If database doesn't exist, try creating it
                if "does not exist" in str(e).lower():
                    self._create_database_if_not_exists()
                    # Try connecting again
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
            
        return self.connection

    def close(self):
        """Close database connection if open."""
        if self.connection and not self.connection.closed:
            self.connection.close()
            self.connection = None
    
    def initialize_schema(self):
        """Create database schema if it doesn't exist."""
        conn = self.connect()
        cursor = conn.cursor()
        
        try:
            # Create messages table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id BIGINT PRIMARY KEY,
                    channel_id BIGINT NOT NULL,
                    channel_name TEXT,
                    guild_id BIGINT,
                    guild_name TEXT,
                    author_id BIGINT NOT NULL,
                    author_name TEXT,
                    author_display_name TEXT,
                    content TEXT,
                    content_length INTEGER,
                    has_media BOOLEAN DEFAULT FALSE,
                    has_links BOOLEAN DEFAULT FALSE,
                    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
                    edited_timestamp TIMESTAMP WITH TIME ZONE,
                    thread_id BIGINT,
                    thread_name TEXT,
                    is_thread_starter BOOLEAN DEFAULT FALSE,
                    reference_message_id BIGINT,
                    reference_channel_id BIGINT,
                    reaction_count INTEGER DEFAULT 0,
                    is_pinned BOOLEAN DEFAULT FALSE,
                    is_valid BOOLEAN DEFAULT TRUE,
                    validation_errors TEXT,
                    archived_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create attachments table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS attachments (
                    id SERIAL PRIMARY KEY,
                    message_id BIGINT NOT NULL,
                    filename TEXT NOT NULL,
                    original_url TEXT NOT NULL,
                    local_path TEXT,
                    content_type TEXT,
                    file_extension TEXT,
                    size_bytes BIGINT,
                    width INTEGER,
                    height INTEGER,
                    downloaded BOOLEAN DEFAULT FALSE,
                    download_error TEXT,
                    checksum TEXT,
                    FOREIGN KEY (message_id) REFERENCES messages(id) ON DELETE CASCADE
                )
            """)
            
            # Create archive_progress table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS archive_progress (
                    channel_id BIGINT PRIMARY KEY,
                    channel_name TEXT,
                    guild_name TEXT,
                    oldest_message_id BIGINT,
                    newest_message_id BIGINT,
                    total_messages INTEGER DEFAULT 0,
                    valid_messages INTEGER DEFAULT 0,
                    invalid_messages INTEGER DEFAULT 0,
                    total_attachments INTEGER DEFAULT 0,
                    downloaded_attachments INTEGER DEFAULT 0,
                    started_at TIMESTAMP WITH TIME ZONE,
                    completed_at TIMESTAMP WITH TIME ZONE,
                    status TEXT DEFAULT 'pending',
                    error_message TEXT
                )
            """)
            
            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_channel ON messages(channel_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_author ON messages(author_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages(timestamp DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_thread ON messages(thread_id) WHERE thread_id IS NOT NULL")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_content ON messages USING gin(to_tsvector('english', content))")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_attachments_message ON attachments(message_id)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_attachments_downloaded ON attachments(downloaded)")
            
            conn.commit()
            logger.info("PostgreSQL schema initialized successfully")
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Error initializing PostgreSQL schema: {e}")
            raise
        finally:
            cursor.close()
    
    def get_stats(self) -> dict:
        """Get database statistics."""
        conn = self.connect()
        cursor = conn.cursor()
        
        try:
            # Get message statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_messages,
                    COUNT(*) FILTER (WHERE is_valid) as valid_messages,
                    COUNT(*) FILTER (WHERE NOT is_valid) as invalid_messages,
                    COUNT(*) FILTER (WHERE content IS NOT NULL AND content != '') as messages_with_content,
                    COUNT(*) FILTER (WHERE has_media) as messages_with_attachments
                FROM messages
            """)
            msg_stats = cursor.fetchone()
            
            # Get attachment statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_attachments,
                    COUNT(*) FILTER (WHERE downloaded) as downloaded_attachments
                FROM attachments
            """)
            att_stats = cursor.fetchone()
            
            # Get database size
            cursor.execute("""
                SELECT pg_size_pretty(pg_database_size(%s)) as db_size
            """, (self.database,))
            size_result = cursor.fetchone()
            
            return {
                'total_messages': msg_stats['total_messages'] or 0,
                'valid_messages': msg_stats['valid_messages'] or 0,
                'invalid_messages': msg_stats['invalid_messages'] or 0,
                'messages_with_content': msg_stats['messages_with_content'] or 0,
                'messages_with_attachments': msg_stats['messages_with_attachments'] or 0,
                'total_attachments': att_stats['total_attachments'] or 0,
                'downloaded_attachments': att_stats['downloaded_attachments'] or 0,
                'db_size_mb': size_result['db_size'] if size_result else '0 bytes'
            }
        finally:
            cursor.close()
