from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Any
from pydantic import BaseModel, Field, HttpUrl, field_validator


class MessageModel(BaseModel):
    """Data model for a Discord message"""
    id: int = Field(..., description="Discord message ID")
    channel_id: int
    channel_name: Optional[str] = None
    guild_id: Optional[int] = None
    guild_name: Optional[str] = None
    author_id: int
    author_name: str
    author_display_name: Optional[str] = None
    content: str = ""
    content_length: int = 0
    has_media: bool = False
    has_links: bool = False
    timestamp: datetime
    edited_timestamp: Optional[datetime] = None
    thread_id: Optional[int] = None
    thread_name: Optional[str] = None
    is_thread_starter: bool = False
    reference_message_id: Optional[int] = None
    reference_channel_id: Optional[int] = None
    reaction_count: int = 0
    is_pinned: bool = False
    is_valid: bool = True
    validation_errors: Optional[str] = None
    archived_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator('timestamp', 'edited_timestamp', mode='before')
    @classmethod
    def parse_datetime(cls, v: Any) -> Optional[datetime]:
        if v is None:
            return None
        if isinstance(v, datetime):
            return v
        if isinstance(v, str):
            try:
                # Handle 'Z' suffix
                return datetime.fromisoformat(v.replace('Z', '+00:00'))
            except ValueError:
                return None
        return None


class AttachmentModel(BaseModel):
    """Data model for a Discord attachment"""
    id: Optional[int] = None
    message_id: int
    filename: str
    original_url: str
    url: str
    local_path: Optional[str] = None
    content_type: Optional[str] = None
    file_extension: Optional[str] = None
    size_bytes: int = 0
    width: Optional[int] = None
    height: Optional[int] = None
    downloaded: bool = False
    download_error: Optional[str] = None
    checksum: Optional[str] = None


class ProgressModel(BaseModel):
    """Data model for channel archiving progress"""
    channel_id: int
    channel_name: Optional[str] = None
    guild_name: Optional[str] = None
    oldest_message_id: Optional[int] = None
    newest_message_id: Optional[int] = None
    total_messages: int = 0
    valid_messages: int = 0
    invalid_messages: int = 0
    total_attachments: int = 0
    downloaded_attachments: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    status: str = "pending"
    error_message: Optional[str] = None
