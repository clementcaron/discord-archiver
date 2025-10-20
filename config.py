#!/usr/bin/env python3
"""
Configuration Loader for Discord Archiver
==========================================

Loads all configuration from .env file and environment variables.
PostgreSQL-only configuration with validation.
"""

import os
from pathlib import Path
from dotenv import load_dotenv
import logging

logger = logging.getLogger(__name__)


def reload_config():
    """Reload configuration from .env file."""
    load_dotenv(override=True)
    
    global TOKEN, CHANNEL_IDS
    global DOWNLOAD_MEDIA, MAX_FILE_SIZE_MB, BATCH_SIZE, CONCURRENT_DOWNLOADS
    global ARCHIVE_PATH, MEDIA_PATH
    global POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DATABASE, POSTGRES_USER, POSTGRES_PASSWORD
    global RATE_LIMIT_DELAY, SAVE_PROGRESS_EVERY, RESUME_FROM_LAST
    
    # Discord settings
    TOKEN = os.getenv("DISCORD_TOKEN")
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN must be set in .env")
    
    # Channel settings
    channel_ids_raw = os.getenv("CHANNEL_IDS", "")
    if channel_ids_raw:
        CHANNEL_IDS = [int(cid.strip()) for cid in channel_ids_raw.split(',') if cid.strip().isdigit()]
    else:
        CHANNEL_IDS = []
        logger.warning("No CHANNEL_IDS specified in .env")
    
    # PostgreSQL settings
    POSTGRES_HOST = os.getenv("POSTGRES_HOST")
    POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
    POSTGRES_DATABASE = os.getenv("POSTGRES_DATABASE")
    POSTGRES_USER = os.getenv("POSTGRES_USER")
    POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")
    
    if not all([POSTGRES_HOST, POSTGRES_DATABASE, POSTGRES_USER, POSTGRES_PASSWORD]):
        raise RuntimeError(
            "PostgreSQL configuration incomplete. Required: "
            "POSTGRES_HOST, POSTGRES_DATABASE, POSTGRES_USER, POSTGRES_PASSWORD"
        )
    
    # Archiving options
    DOWNLOAD_MEDIA = os.getenv("DOWNLOAD_MEDIA", "true").lower() == "true"
    MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "100"))
    BATCH_SIZE = int(os.getenv("BATCH_SIZE", "100"))
    CONCURRENT_DOWNLOADS = int(os.getenv("CONCURRENT_DOWNLOADS", "5"))
    
    # Storage paths
    ARCHIVE_PATH = Path(os.getenv("ARCHIVE_PATH", "./archive_data"))
    MEDIA_PATH = ARCHIVE_PATH / "media"
    
    ARCHIVE_PATH.mkdir(parents=True, exist_ok=True)
    MEDIA_PATH.mkdir(parents=True, exist_ok=True)
    (MEDIA_PATH / "images").mkdir(exist_ok=True)
    (MEDIA_PATH / "videos").mkdir(exist_ok=True)
    (MEDIA_PATH / "files").mkdir(exist_ok=True)
    
    # Performance settings
    RATE_LIMIT_DELAY = float(os.getenv("RATE_LIMIT_DELAY", "0.5"))
    SAVE_PROGRESS_EVERY = int(os.getenv("SAVE_PROGRESS_EVERY", "1000"))
    RESUME_FROM_LAST = os.getenv("RESUME_FROM_LAST", "true").lower() == "true"
    
    logger.info("Configuration loaded successfully")
    logger.info(f"  PostgreSQL: {POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DATABASE}")
    logger.info(f"  Media: {MEDIA_PATH}")
    logger.info(f"  Channels: {len(CHANNEL_IDS)}")
    logger.info(f"  Download media: {DOWNLOAD_MEDIA}")


# Load configuration
reload_config()

# Runtime flags (set by main.py)
VERBOSE_LOGGING = False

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
            return MEDIA_PATH / category
    return MEDIA_PATH / 'files'


def get_channel_ids_from_args(args_channel_ids=None):
    """Get channel IDs from command-line arguments or configuration."""
    if args_channel_ids:
        return [int(cid) for cid in args_channel_ids]
    return CHANNEL_IDS
