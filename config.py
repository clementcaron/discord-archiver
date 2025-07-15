"""Configuration loader for Discord bot scanner."""

import os
import datetime as dt
from dotenv import load_dotenv

def reload_config():
    """Reload configuration from .env file"""
    # Force reload of environment variables
    load_dotenv(override=True)
    
    global TOKEN, EMOJI_RAW, EMOJIS, CUTOFF_RAW, CUTOFF, FILTER_CHANNEL_ID, FILTER_CHANNEL_ID_INT
    global BATCH_SIZE, MAX_CONCURRENT_CHANNELS, RATE_LIMIT_DELAY
    
    # Required settings
    TOKEN = os.getenv("DISCORD_TOKEN")
    EMOJI_RAW = os.getenv("EMOJI")

    if not TOKEN or not EMOJI_RAW:
        raise RuntimeError("DISCORD_TOKEN and EMOJI must be set in .env")

    # Parse emojis (support multiple)
    EMOJIS = [emoji.strip() for emoji in EMOJI_RAW.split(',')]

    # Optional settings
    CUTOFF_RAW = os.getenv("CUTOFF")
    CUTOFF = dt.datetime.fromisoformat(CUTOFF_RAW) if CUTOFF_RAW else None

    FILTER_CHANNEL_ID = os.getenv("FILTER_CHANNEL_ID")
    FILTER_CHANNEL_ID_INT = int(FILTER_CHANNEL_ID) if FILTER_CHANNEL_ID and FILTER_CHANNEL_ID.isdigit() else None

    # Performance settings
    BATCH_SIZE = int(os.getenv("BATCH_SIZE", "100"))
    MAX_CONCURRENT_CHANNELS = int(os.getenv("MAX_CONCURRENT_CHANNELS", "3"))
    RATE_LIMIT_DELAY = float(os.getenv("RATE_LIMIT_DELAY", "0.5"))

# Load initial configuration
reload_config()

# File paths
RESUME_FILE = "scan_progress.json"
CSV_OUTPUT = "my_reacted_messages.csv"
HTML_OUTPUT = "my_reacted_messages.html"
JSON_OUTPUT = "messages_data.json"
