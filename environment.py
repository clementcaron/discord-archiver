from __future__ import annotations

import os
from pathlib import Path
from typing import List, Any
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration settings for the Discord Archiver"""
    
    # Discord settings
    discord_token: str = Field(..., alias="DISCORD_TOKEN")
    channel_ids: Any = Field(default_factory=list, alias="CHANNEL_IDS")
    
    @field_validator("channel_ids", mode="before")
    @classmethod
    def parse_channel_ids(cls, v: Any) -> list[int]:
        if not v:
            return []
        if isinstance(v, list):
            return [int(cid) for cid in v]
        if isinstance(v, str):
            # Support comma-separated or space-separated IDs
            # Split by comma first, then handle whitespace
            ids = v.replace(",", " ").split()
            return [int(cid) for cid in ids if cid.isdigit()]
        return []

    # Database settings
    db_type: str = Field("sqlite", alias="DB_TYPE")  # 'sqlite' or 'postgres'
    sqlite_path: Path = Field(Path("./archive_data/discord_archiver.db"), alias="SQLITE_PATH")

    # PostgreSQL settings (optional if db_type is sqlite)
    postgres_host: str = Field("localhost", alias="POSTGRES_HOST")
    postgres_port: int = Field(5432, alias="POSTGRES_PORT")
    postgres_database: str = Field("discord_archive", alias="POSTGRES_DATABASE")
    postgres_user: str = Field("discord_user", alias="POSTGRES_USER")
    postgres_password: str = Field("", alias="POSTGRES_PASSWORD")

    # Archiving options
    download_media: bool = Field(True, alias="DOWNLOAD_MEDIA")
    max_file_size_mb: int = Field(100, alias="MAX_FILE_SIZE_MB")
    batch_size: int = Field(100, alias="BATCH_SIZE")
    concurrent_downloads: int = Field(5, alias="CONCURRENT_DOWNLOADS")

    # Storage paths
    archive_path: Path = Field(Path("./archive_data"), alias="ARCHIVE_PATH")
    
    @property
    def media_path(self) -> Path:
        return self.archive_path / "media"

    # Performance settings
    rate_limit_delay: float = Field(0.5, alias="RATE_LIMIT_DELAY")
    resume_from_last: bool = Field(True, alias="RESUME_FROM_LAST")

    # Runtime flags (not from env)
    verbose_logging: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )


# Singleton settings instance
_settings = Settings()


def discord_token() -> str:
    """Get Discord token"""
    return _settings.discord_token


def channel_ids() -> list[int]:
    """Get list of channel IDs to archive"""
    return _settings.channel_ids


def db_type() -> str:
    """Get database type (sqlite or postgres)"""
    return _settings.db_type.lower()


def sqlite_path() -> Path:
    """Get path to SQLite database"""
    return _settings.sqlite_path


def postgres_config() -> dict:
    """Get PostgreSQL connection configuration"""
    return {
        "host": _settings.postgres_host,
        "port": _settings.postgres_port,
        "database": _settings.postgres_database,
        "user": _settings.postgres_user,
        "password": _settings.postgres_password,
    }


def download_media() -> bool:
    """Check if media downloading is enabled"""
    return _settings.download_media


def archive_path() -> Path:
    """Get archive base path"""
    return _settings.archive_path


def media_path() -> Path:
    """Get media storage path"""
    return _settings.media_path


def rate_limit_delay() -> float:
    """Get rate limit delay between batches"""
    return _settings.rate_limit_delay


def batch_size() -> int:
    """Get message fetch batch size"""
    return _settings.batch_size


def resume_from_last() -> bool:
    """Check if resume is enabled"""
    return _settings.resume_from_last


def set_verbose_logging(enabled: bool):
    """Set verbose logging flag"""
    _settings.verbose_logging = enabled


def is_verbose_logging() -> bool:
    """Check if verbose logging is enabled"""
    return _settings.verbose_logging


# Constants
DISCORD_MESSAGE_LIMIT = 100
DISCORD_RATE_LIMIT = 50

FILE_CATEGORIES = {
    'images': ['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg'],
    'videos': ['mp4', 'mov', 'webm', 'avi', 'mkv', 'flv', 'm4v', 'wmv'],
    'files': []
}


def get_media_folder(filename: str) -> Path:
    """Get the appropriate media subfolder for a file."""
    extension = filename.split('.')[-1].lower() if '.' in filename else ''
    for category, extensions in FILE_CATEGORIES.items():
        if extension in extensions:
            return media_path() / category
    return media_path() / 'files'


def ensure_directories():
    """Ensure all required directories exist"""
    archive_path().mkdir(parents=True, exist_ok=True)
    media_path().mkdir(parents=True, exist_ok=True)
    (media_path() / "images").mkdir(exist_ok=True)
    (media_path() / "videos").mkdir(exist_ok=True)
    (media_path() / "files").mkdir(exist_ok=True)
