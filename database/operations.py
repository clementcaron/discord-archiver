#!/usr/bin/env python3
"""
PostgreSQL Database Operations
===============================

Provides CRUD operations for the database.
All operations use parameterized queries to prevent SQL injection.
"""

import psycopg2
from typing import List, Dict, Optional, Any
import logging

logger = logging.getLogger(__name__)


class DatabaseOperations:
    """Handles all database operations for the Discord archiver."""
    
    def __init__(self, connection: psycopg2.extensions.connection):
        """Initialize database operations with an active connection."""
        self.conn = connection
        
    def insert_message(self, message_data: Dict[str, Any], validation: Optional[tuple] = None) -> bool:
        """Insert a message into the database.
        
        Args:
            message_data: Message fields dictionary
            validation: Optional tuple of (is_valid, errors) to add validation info
        """
        try:
            # Add validation data if provided
            if validation:
                is_valid, errors = validation
                message_data['is_valid'] = is_valid
                message_data['validation_errors'] = str(errors) if errors else None
            else:
                message_data.setdefault('is_valid', True)
                message_data.setdefault('validation_errors', None)
            
            cursor = self.conn.cursor()
            cursor.execute("""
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
            """, message_data)
            self.conn.commit()
            cursor.close()
            return True
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error inserting message: {e}")
            return False
    
    def insert_attachment(self, attachment_data: Dict[str, Any]) -> Optional[int]:
        """Insert an attachment into the database."""
        try:
            # Set defaults for optional fields
            attachment_data.setdefault('local_path', None)
            attachment_data.setdefault('download_error', None)
            attachment_data.setdefault('checksum', None)
            attachment_data.setdefault('downloaded', False)
            
            cursor = self.conn.cursor()
            cursor.execute("""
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
            """, attachment_data)
            attachment_id = cursor.fetchone()['id']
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
        cursor.execute("""
            SELECT * FROM messages 
            WHERE channel_id = %s 
            ORDER BY timestamp DESC 
            LIMIT %s
        """, (channel_id, limit))
        results = cursor.fetchall()
        cursor.close()
        return results
    
    def message_exists(self, message_id: int) -> bool:
        """Check if a message already exists in the database."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT 1 FROM messages WHERE id = %s LIMIT 1", (message_id,))
        exists = cursor.fetchone() is not None
        cursor.close()
        return exists
    
    def get_validation_report(self) -> Dict[str, Any]:
        """Get validation statistics for all archived messages."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT 
                COUNT(*) as total_messages,
                SUM(CASE WHEN is_valid THEN 1 ELSE 0 END) as valid_messages,
                SUM(CASE WHEN NOT is_valid THEN 1 ELSE 0 END) as invalid_messages,
                COUNT(DISTINCT channel_id) as total_channels
            FROM messages
        """)
        stats = cursor.fetchone()
        cursor.close()
        
        total = stats['total_messages'] or 0
        valid = stats['valid_messages'] or 0
        invalid = stats['invalid_messages'] or 0
        channels = stats['total_channels'] or 0
        
        return {
            'total_messages': total,
            'valid_messages': valid,
            'invalid_messages': invalid,
            'validation_rate': (valid / total * 100) if total > 0 else 0,
            'total_channels': channels,
            'common_errors': []  # Could be enhanced to return actual error stats
        }
    
    def get_progress(self, channel_id: int) -> Optional[Dict[str, Any]]:
        """Get archive progress for a channel."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM archive_progress 
            WHERE channel_id = %s
        """, (channel_id,))
        result = cursor.fetchone()
        cursor.close()
        return dict(result) if result else None
    
    def init_progress(self, channel_id: int, channel_name: str, 
                     guild_id: Optional[int] = None, guild_name: Optional[str] = None):
        """Initialize progress tracking for a channel."""
        from datetime import datetime
        
        cursor = self.conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO archive_progress (
                    channel_id, channel_name, guild_name,
                    started_at, status
                ) VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (channel_id) DO UPDATE SET
                    channel_name = EXCLUDED.channel_name,
                    guild_name = EXCLUDED.guild_name,
                    started_at = EXCLUDED.started_at,
                    status = EXCLUDED.status
            """, (channel_id, channel_name, guild_name, datetime.utcnow(), 'in_progress'))
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error initializing progress: {e}")
        finally:
            cursor.close()
    
    def complete_progress(self, channel_id: int, success: bool = True, 
                         error_message: Optional[str] = None):
        """Mark channel archiving as complete."""
        from datetime import datetime
        
        status = 'completed' if success else 'failed'
        cursor = self.conn.cursor()
        try:
            cursor.execute("""
                UPDATE archive_progress 
                SET completed_at = %s, status = %s, error_message = %s
                WHERE channel_id = %s
            """, (datetime.utcnow(), status, error_message, channel_id))
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error completing progress: {e}")
        finally:
            cursor.close()
    
    def update_progress(self, channel_id: int, **kwargs):
        """Update progress statistics for a channel (accepts keyword arguments)."""
        # Build update query dynamically based on provided kwargs
        valid_fields = [
            'oldest_message_id', 'newest_message_id', 
            'total_messages', 'valid_messages', 'invalid_messages',
            'total_attachments', 'downloaded_attachments'
        ]
        
        updates = []
        values = []
        for field in valid_fields:
            if field in kwargs:
                updates.append(f"{field} = %s")
                values.append(kwargs[field])
        
        if not updates:
            return
        
        values.append(channel_id)
        query = f"UPDATE archive_progress SET {', '.join(updates)} WHERE channel_id = %s"
        
        cursor = self.conn.cursor()
        try:
            cursor.execute(query, values)
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error updating progress: {e}")
        finally:
            cursor.close()
    
    def update_progress_dict(self, progress_data: Dict[str, Any]) -> bool:
        """Update or insert archive progress for a channel (using dict with all fields)."""
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT INTO archive_progress (
                    channel_id, channel_name, guild_name,
                    oldest_message_id, newest_message_id,
                    total_messages, valid_messages, invalid_messages,
                    total_attachments, downloaded_attachments,
                    started_at, completed_at, status, error_message
                ) VALUES (
                    %(channel_id)s, %(channel_name)s, %(guild_name)s,
                    %(oldest_message_id)s, %(newest_message_id)s,
                    %(total_messages)s, %(valid_messages)s, %(invalid_messages)s,
                    %(total_attachments)s, %(downloaded_attachments)s,
                    %(started_at)s, %(completed_at)s, %(status)s, %(error_message)s
                )
                ON CONFLICT (channel_id) DO UPDATE SET
                    oldest_message_id = EXCLUDED.oldest_message_id,
                    newest_message_id = EXCLUDED.newest_message_id,
                    total_messages = EXCLUDED.total_messages,
                    valid_messages = EXCLUDED.valid_messages,
                    invalid_messages = EXCLUDED.invalid_messages,
                    total_attachments = EXCLUDED.total_attachments,
                    downloaded_attachments = EXCLUDED.downloaded_attachments,
                    completed_at = EXCLUDED.completed_at,
                    status = EXCLUDED.status,
                    error_message = EXCLUDED.error_message
            """, progress_data)
            self.conn.commit()
            cursor.close()
            return True
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Error updating progress: {e}")
            return False
    
    def get_thread_messages(self, thread_id: int) -> List[Dict[str, Any]]:
        """Get all messages in a specific thread."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM messages 
            WHERE thread_id = %s 
            ORDER BY timestamp ASC
        """, (thread_id,))
        results = cursor.fetchall()
        cursor.close()
        return results
    
    def get_reply_chain(self, message_id: int) -> List[Dict[str, Any]]:
        """Get the reply chain for a message (recursive)."""
        cursor = self.conn.cursor()
        cursor.execute("""
            WITH RECURSIVE reply_chain AS (
                SELECT * FROM messages WHERE id = %s
                UNION
                SELECT m.* FROM messages m
                INNER JOIN reply_chain rc ON m.reference_message_id = rc.id
            )
            SELECT * FROM reply_chain ORDER BY timestamp ASC
        """, (message_id,))
        results = cursor.fetchall()
        cursor.close()
        return results
    
    def get_attachments_by_message(self, message_id: int) -> List[Dict[str, Any]]:
        """Get all attachments for a specific message."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM attachments 
            WHERE message_id = %s
        """, (message_id,))
        results = cursor.fetchall()
        cursor.close()
        return results
