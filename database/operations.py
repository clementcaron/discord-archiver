from __future__ import annotations

import logging
from datetime import datetime
from typing import List, Dict, Optional, Any, Union
import sqlite3

# Optional dependency
try:
    import psycopg2
    HAS_POSTGRES = True
except ImportError:
    HAS_POSTGRES = False

from core.models import MessageModel, AttachmentModel, ProgressModel
import environment

logger = logging.getLogger(__name__)


class DatabaseOperations:
    """Handles database operations for both SQLite and PostgreSQL backends."""
    
    def __init__(self, connection: Union[sqlite3.Connection, Any], db_type: Optional[str] = None):
        """Initialize database operations with an active connection."""
        self.conn = connection
        self.db_type = db_type.lower() if db_type else environment.db_type()
        
    def _fmt(self, query: str) -> str:
        """Format query placeholders based on database type."""
        if self.db_type == 'sqlite':
            # Convert %(key)s to :key
            import re
            return re.sub(r'%\((\w+)\)s', r':\1', query).replace('%s', '?')
        return query

    def insert_message(self, message: MessageModel) -> bool:
        """Insert a message into the database."""
        try:
            cursor = self.conn.cursor()
            query = self._fmt("""
                INSERT INTO messages (
                    id, channel_id, channel_name, guild_id, guild_name,
                    author_id, author_name, author_display_name,
                    content, content_length, has_media, has_links,
                    timestamp, edited_timestamp,
                    thread_id, thread_name, is_thread_starter,
                    reference_message_id, reference_channel_id,
                    reaction_count, is_pinned,
                    is_valid, validation_errors
                ) VALUES (
                    %(id)s, %(channel_id)s, %(channel_name)s, %(guild_id)s, %(guild_name)s,
                    %(author_id)s, %(author_name)s, %(author_display_name)s,
                    %(content)s, %(content_length)s, %(has_media)s, %(has_links)s,
                    %(timestamp)s, %(edited_timestamp)s,
                    %(thread_id)s, %(thread_name)s, %(is_thread_starter)s,
                    %(reference_message_id)s, %(reference_channel_id)s,
                    %(reaction_count)s, %(is_pinned)s,
                    %(is_valid)s, %(validation_errors)s
                )
                ON CONFLICT (id) DO NOTHING
            """)
            cursor.execute(query, message.model_dump())
            self.conn.commit()
            cursor.close()
            return True
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error inserting message: {e}")
            return False
    
    def insert_attachment(self, attachment: AttachmentModel) -> Optional[int]:
        """Insert an attachment into the database."""
        try:
            cursor = self.conn.cursor()
            query = self._fmt("""
                INSERT INTO attachments (
                    message_id, filename, original_url, local_path,
                    content_type, file_extension, size_bytes,
                    width, height, downloaded, download_error, checksum
                ) VALUES (
                    %(message_id)s, %(filename)s, %(original_url)s, %(local_path)s,
                    %(content_type)s, %(file_extension)s, %(size_bytes)s,
                    %(width)s, %(height)s, %(downloaded)s, %(download_error)s, %(checksum)s
                )
                RETURNING id
            """)
            cursor.execute(query, attachment.model_dump())
            result = cursor.fetchone()
            # Handle different result formats (Dict for Postgres, Row/Tuple for SQLite)
            if result:
                if hasattr(result, 'keys'): # RealDictCursor or sqlite3.Row
                    attachment_id = result['id']
                else: # Fallback for tuple
                    attachment_id = result[0]
            else:
                attachment_id = None
                
            self.conn.commit()
            cursor.close()
            return attachment_id
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error inserting attachment: {e}")
            return None
    
    def get_messages_by_channel(self, channel_id: int, limit: int = 100) -> List[Dict[str, Any]]:
        """Get messages from a specific channel."""
        cursor = self.conn.cursor()
        query = self._fmt("""
            SELECT * FROM messages 
            WHERE channel_id = %s 
            ORDER BY timestamp DESC 
            LIMIT %s
        """)
        cursor.execute(query, (channel_id, limit))
        results = cursor.fetchall()
        cursor.close()
        return [dict(r) for r in results]
    
    def message_exists(self, message_id: int) -> bool:
        """Check if a message already exists in the database."""
        cursor = self.conn.cursor()
        query = self._fmt("SELECT 1 FROM messages WHERE id = %s LIMIT 1")
        cursor.execute(query, (message_id,))
        exists = cursor.fetchone() is not None
        cursor.close()
        return exists
    
    def get_validation_report(self) -> Dict[str, Any]:
        """Get validation statistics for all archived messages."""
        cursor = self.conn.cursor()
        # Use portable CASE WHEN instead of Postgres FILTER
        query = """
            SELECT 
                COUNT(*) as total_messages,
                SUM(CASE WHEN is_valid THEN 1 ELSE 0 END) as valid_messages,
                SUM(CASE WHEN NOT is_valid THEN 1 ELSE 0 END) as invalid_messages,
                COUNT(DISTINCT channel_id) as total_channels
            FROM messages
        """
        cursor.execute(query)
        res = cursor.fetchone()
        stats = dict(res) if res else {}
        cursor.close()
        
        total = stats.get('total_messages') or 0
        valid = stats.get('valid_messages') or 0
        invalid = stats.get('invalid_messages') or 0
        channels = stats.get('total_channels') or 0
        
        return {
            'total_messages': total,
            'valid_messages': valid,
            'invalid_messages': invalid,
            'validation_rate': round((valid / total * 100), 2) if total > 0 else 0,
            'total_channels': channels,
            'common_errors': []
        }
    
    def get_progress(self, channel_id: int) -> Optional[ProgressModel]:
        """Get archive progress for a channel."""
        cursor = self.conn.cursor()
        query = self._fmt("""
            SELECT * FROM archive_progress 
            WHERE channel_id = %s
        """)
        cursor.execute(query, (channel_id,))
        res = cursor.fetchone()
        result = dict(res) if res else None
        cursor.close()
        return ProgressModel(**result) if result else None
    
    def init_progress(self, channel_id: int, channel_name: str, 
                     guild_id: Optional[int] = None, guild_name: Optional[str] = None) -> None:
        """Initialize progress tracking for a channel."""
        cursor = self.conn.cursor()
        try:
            # Common syntax for ON CONFLICT DO UPDATE
            query = self._fmt("""
                INSERT INTO archive_progress (
                    channel_id, channel_name, guild_name,
                    started_at, status
                ) VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (channel_id) DO UPDATE SET
                    channel_name = EXCLUDED.channel_name,
                    guild_name = EXCLUDED.guild_name,
                    started_at = EXCLUDED.started_at,
                    status = EXCLUDED.status
            """)
            cursor.execute(query, (channel_id, channel_name, guild_name, datetime.utcnow(), 'in_progress'))
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error initializing progress: {e}")
        finally:
            cursor.close()
    
    def complete_progress(self, channel_id: int, success: bool = True, 
                          error_message: Optional[str] = None) -> None:
        """Mark channel archiving as complete."""
        status = 'completed' if success else 'failed'
        cursor = self.conn.cursor()
        try:
            query = self._fmt("""
                UPDATE archive_progress 
                SET completed_at = %s, status = %s, error_message = %s
                WHERE channel_id = %s
            """)
            cursor.execute(query, (datetime.utcnow(), status, error_message, channel_id))
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error completing progress: {e}")
        finally:
            cursor.close()
    
    def update_progress(self, channel_id: int, **kwargs) -> None:
        """Update progress statistics for a channel (accepts keyword arguments)."""
        valid_fields = [
            'oldest_message_id', 'newest_message_id', 
            'total_messages', 'valid_messages', 'invalid_messages',
            'total_attachments', 'downloaded_attachments'
        ]
        
        updates = []
        values = []
        for field in valid_fields:
            if field in kwargs:
                updates.append(f"{field} = {self._fmt('%s')}")
                values.append(kwargs[field])
        
        if not updates:
            return
        
        values.append(channel_id)
        query = f"UPDATE archive_progress SET {', '.join(updates)} WHERE channel_id = {self._fmt('%s')}"
        
        cursor = self.conn.cursor()
        try:
            cursor.execute(query, values)
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error updating progress: {e}")
        finally:
            cursor.close()

    def get_message_count(self, channel_id: int) -> int:
        """Get existing message count for a channel."""
        cursor = self.conn.cursor()
        query = self._fmt("SELECT COUNT(*) as count FROM messages WHERE channel_id = %s")
        cursor.execute(query, (channel_id,))
        result = cursor.fetchone()
        cursor.close()
        if result:
            return dict(result).get('count', 0) if hasattr(result, 'keys') else result[0]
        return 0

    def update_final_progress_stats(self, channel_id: int) -> None:
        """Update progress table with actual statistics from database."""
        cursor = self.conn.cursor()
        try:
            # Use portable CASE WHEN
            query = self._fmt("""
                SELECT 
                    COUNT(*) as total_messages,
                    SUM(CASE WHEN is_valid THEN 1 ELSE 0 END) as valid_messages,
                    SUM(CASE WHEN NOT is_valid THEN 1 ELSE 0 END) as invalid_messages,
                    MIN(id) as oldest_message_id,
                    MAX(id) as newest_message_id
                FROM messages
                WHERE channel_id = %s
            """)
            cursor.execute(query, (channel_id,))
            res = cursor.fetchone()
            stats = dict(res) if res else {}
            
            if stats and stats.get('total_messages', 0) > 0:
                # Get attachment stats
                att_query = self._fmt("""
                    SELECT COUNT(*) as total_attachments
                    FROM attachments a
                    JOIN messages m ON a.message_id = m.id
                    WHERE m.channel_id = %s
                """)
                cursor.execute(att_query, (channel_id,))
                att_res = cursor.fetchone()
                att_stats = dict(att_res) if att_res else {}
                
                # Update progress with actual stats
                self.update_progress(
                    channel_id,
                    oldest_message_id=stats.get('oldest_message_id'),
                    newest_message_id=stats.get('newest_message_id'),
                    total_messages=stats.get('total_messages'),
                    valid_messages=stats.get('valid_messages'),
                    invalid_messages=stats.get('invalid_messages'),
                    total_attachments=att_stats.get('total_attachments') or 0
                )
        finally:
            cursor.close()
    
    def get_thread_messages(self, thread_id: int) -> List[Dict[str, Any]]:
        """Get all messages in a specific thread."""
        cursor = self.conn.cursor()
        query = self._fmt("""
            SELECT * FROM messages 
            WHERE thread_id = %s 
            ORDER BY timestamp ASC
        """)
        cursor.execute(query, (thread_id,))
        results = cursor.fetchall()
        cursor.close()
        return [dict(r) for r in results]
    
    def get_reply_chain(self, message_id: int) -> List[Dict[str, Any]]:
        """Get the reply chain for a message (recursive)."""
        cursor = self.conn.cursor()
        # SQLite supports WITH RECURSIVE since 3.8.3
        query = self._fmt("""
            WITH RECURSIVE reply_chain AS (
                SELECT * FROM messages WHERE id = %s
                UNION
                SELECT m.* FROM messages m
                INNER JOIN reply_chain rc ON m.reference_message_id = rc.id
            )
            SELECT * FROM reply_chain ORDER BY timestamp ASC
        """)
        cursor.execute(query, (message_id,))
        results = cursor.fetchall()
        cursor.close()
        return [dict(r) for r in results]
    
    def get_attachments_by_message(self, message_id: int) -> List[Dict[str, Any]]:
        """Get all attachments for a specific message."""
        cursor = self.conn.cursor()
        query = self._fmt("""
            SELECT * FROM attachments 
            WHERE message_id = %s
        """)
        cursor.execute(query, (message_id,))
        results = cursor.fetchall()
        cursor.close()
        return [dict(r) for r in results]

