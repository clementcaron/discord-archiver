# Discord Channel Archiver

Archive Discord channels to a PostgreSQL database for RAG (Retrieval-Augmented Generation) or analysis.

## Features

- 📦 **Complete archival**: Messages, attachments, threads, replies, reactions
- �� **PostgreSQL database**: Production-ready with full-text search
- 📥 **Inline downloads**: Attachments downloaded as messages are processed
- ✅ **Data validation**: Quality checks and sanitization for RAG use
- 🔄 **Resume capability**: Automatic checkpoints every 1000 messages
- 📊 **Real-time progress**: Shows download percentages and speed
- �� **Query interface**: CLI tool for exploring archived data

---

## Quick Start

### 1. Install PostgreSQL

```bash
# Ubuntu/Debian
sudo apt update
sudo apt install postgresql postgresql-contrib

# macOS
brew install postgresql@15

# Verify installation
psql --version
```

### 2. Setup Database

```bash
# Create database and user
sudo -u postgres psql

-- In PostgreSQL prompt:
CREATE DATABASE discord_archive;
CREATE USER discord_user WITH ENCRYPTED PASSWORD 'your_secure_password';
GRANT ALL PRIVILEGES ON DATABASE discord_archive TO discord_user;
\c discord_archive
GRANT ALL ON SCHEMA public TO discord_user;
\q
```

### 3. Setup Project

```bash
# Clone and navigate
cd discord-bot

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your credentials
```

### 4. Get Discord Bot Token

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Create a new application
3. Go to "Bot" section and create a bot
4. Copy the token and paste it in `.env` as `DISCORD_TOKEN`
5. Enable "Message Content Intent" under Privileged Gateway Intents
6. Invite bot to your server with permissions: `Read Messages`, `Read Message History`

### 5. Get Channel IDs

1. Enable Developer Mode in Discord (Settings → Advanced → Developer Mode)
2. Right-click on a channel → Copy Channel ID
3. Add to `.env` as `CHANNEL_IDS=123456789012345678`

### 6. Initialize Database

```bash
# Create database schema
python3 setup.py
```

### 7. Start Archiving

```bash
# Archive channels specified in .env
python3 main.py

# Or specify channels directly
python3 main.py --channel 123456789012345678

# Archive multiple channels
python3 main.py --channel 111111111 222222222 333333333
```

---

## Configuration

### Environment Variables (.env)

```bash
# ==================== REQUIRED ====================
DISCORD_TOKEN=your_bot_token_here
CHANNEL_IDS=123456789012345678

# PostgreSQL Connection
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DATABASE=discord_archive
POSTGRES_USER=discord_user
POSTGRES_PASSWORD=your_secure_password

# ==================== ARCHIVING OPTIONS ====================
DOWNLOAD_MEDIA=true              # Download attachments (images, videos, files)
MAX_FILE_SIZE_MB=100             # Skip files larger than this (MB)
BATCH_SIZE=100                   # Messages per API call (max 100)
CONCURRENT_DOWNLOADS=5           # Parallel downloads
RATE_LIMIT_DELAY=0.5             # Delay between API calls (seconds)

# ==================== PERFORMANCE ====================
SAVE_PROGRESS_EVERY=1000         # Checkpoint interval
RESUME_FROM_LAST=true            # Resume from last checkpoint
LOG_LEVEL=INFO                   # DEBUG, INFO, WARNING, ERROR
```

---

## Usage

### Archive Commands

```bash
# Basic archiving (clean output with progress bar)
python3 main.py

# Verbose mode (detailed logging with timestamps)
python3 main.py --verbose

# Specific channels
python3 main.py --channel 123456789

# Multiple channels
python3 main.py --channel 111111111 222222222

# Start fresh (ignore checkpoints)
python3 main.py --no-resume

# Debug mode with verbose logging
python3 main.py --log-level DEBUG --verbose

# View statistics
python3 main.py --stats
```

### Output Modes

**Normal mode** (default): Clean output with progress bars
```
══════════════════════════════════════════════════════════════════════
🤖 Discord Archiver
══════════════════════════════════════════════════════════════════════
📋 Channels: 1
💾 Database: localhost/discord_archive
📁 Media: ./archive_data/media
══════════════════════════════════════════════════════════════════════

🔗 Connected as: YourBot

💾 Connecting to database...
   Database: 231,234 total messages

📂 Channel: #general
   Existing: 231,234 messages
   Resume: From message 1234567890
📥 #general              |████████████████████| 5432/5432 [01:23<00:00, 65.2msg/s]
──────────────────────────────────────────────────────────────────────
✅ Archived 5,432 new messages
📊 Total in database: 236,666 messages
──────────────────────────────────────────────────────────────────────
```

**Verbose mode** (`--verbose`): Detailed logging with timestamps
```
2025-10-20 15:30:45 - main - INFO - 🚀 Starting Discord Archiver
2025-10-20 15:30:45 - core.bot - INFO - 📂 Initializing database...
2025-10-20 15:30:46 - core.archiver - INFO - 📁 Resuming from message ID: 1234567890
...
```

### Direct Database Access

```bash
# Connect to database
psql -h localhost -U discord_user -d discord_archive

# List all tables
\dt

# Show table structure
\d messages
\d attachments
\d archive_progress

# View table sizes
\dt+

# Count records
SELECT COUNT(*) FROM messages;
SELECT COUNT(*) FROM attachments;

# View recent messages
SELECT author_name, content, timestamp 
FROM messages 
ORDER BY timestamp DESC 
LIMIT 10;

# Exit psql
\q
```

---

## Database Schema

### Messages Table

Stores all Discord messages with comprehensive metadata.

| Column | Type | Description |
|--------|------|-------------|
| `id` | BIGINT | Discord message ID (primary key) |
| `channel_id` | BIGINT | Channel ID |
| `channel_name` | TEXT | Channel name |
| `guild_id` | BIGINT | Server ID |
| `guild_name` | TEXT | Server name |
| `author_id` | BIGINT | User ID |
| `author_name` | TEXT | Username |
| `author_display_name` | TEXT | Display name |
| `content` | TEXT | Message text (sanitized) |
| `content_length` | INTEGER | Character count |
| `has_media` | BOOLEAN | Has attachments |
| `has_links` | BOOLEAN | Contains URLs |
| `timestamp` | TIMESTAMP | Message creation time |
| `edited_timestamp` | TIMESTAMP | Last edit time |
| `thread_id` | BIGINT | Thread ID (if in thread) |
| `thread_name` | TEXT | Thread name |
| `is_thread_starter` | BOOLEAN | Starts a thread |
| `reference_message_id` | BIGINT | Replied-to message ID |
| `reference_channel_id` | BIGINT | Replied-to channel ID |
| `reaction_count` | INTEGER | Total reactions |
| `is_pinned` | BOOLEAN | Pinned message |
| `is_valid` | BOOLEAN | Passed validation |
| `validation_errors` | TEXT | Validation error details |
| `archived_at` | TIMESTAMP | Archive timestamp |

**Indexes**: `id`, `channel_id`, `author_id`, `timestamp`, `thread_id`, `reference_message_id`

### Attachments Table

Stores file metadata and local paths for downloaded attachments.

| Column | Type | Description |
|--------|------|-------------|
| `id` | SERIAL | Auto-increment ID |
| `message_id` | BIGINT | Foreign key to messages |
| `filename` | TEXT | Original filename |
| `original_url` | TEXT | Discord CDN URL |
| `local_path` | TEXT | Local file path |
| `content_type` | TEXT | MIME type |
| `file_extension` | TEXT | File extension |
| `size_bytes` | BIGINT | File size |
| `width` | INTEGER | Image/video width |
| `height` | INTEGER | Image/video height |
| `downloaded` | BOOLEAN | Download status |
| `download_error` | TEXT | Error message |
| `checksum` | TEXT | SHA256 checksum |

**Indexes**: `message_id`, `content_type`, `downloaded`

### Archive Progress Table

Tracks archiving progress per channel for resume capability.

| Column | Type | Description |
|--------|------|-------------|
| `id` | SERIAL | Auto-increment ID |
| `channel_id` | BIGINT | Channel ID (unique) |
| `channel_name` | TEXT | Channel name |
| `guild_name` | TEXT | Server name |
| `oldest_message_id` | BIGINT | Oldest archived message |
| `newest_message_id` | BIGINT | Newest archived message |
| `total_messages` | INTEGER | Total messages archived |
| `valid_messages` | INTEGER | Valid messages |
| `invalid_messages` | INTEGER | Invalid messages |
| `total_attachments` | INTEGER | Total attachments |
| `downloaded_attachments` | INTEGER | Downloaded attachments |
| `started_at` | TIMESTAMP | Archive start time |
| `completed_at` | TIMESTAMP | Archive completion time |
| `status` | TEXT | 'in_progress', 'completed', 'failed' |
| `error_message` | TEXT | Error details |

---

## How It Works

1. **Batch Fetching**: Retrieves messages in batches (100 per API call)
2. **Validation**: Validates message data quality for RAG use
3. **Sanitization**: Cleans text (removes mentions, formatting)
4. **Inline Downloads**: Downloads each attachment immediately after processing message
5. **Checksum Verification**: SHA256 hash for file integrity
6. **Database Insertion**: Stores message and attachment metadata in PostgreSQL
7. **Progress Checkpoints**: Saves state every 1000 messages
8. **Resume**: Continues from last checkpoint if interrupted
