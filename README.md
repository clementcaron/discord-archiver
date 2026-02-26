# Discord Channel Archiver

Archive Discord channel messages to a PostgreSQL database. Supports resuming interrupted runs, attachment downloads, threads, and reply chains.

---

## Setup

### 1. Install PostgreSQL

```bash
# Ubuntu/Debian
sudo apt update && sudo apt install postgresql postgresql-contrib

# macOS
brew install postgresql@15
```

### 2. Create database and user

```bash
sudo -u postgres psql
```

```sql
CREATE DATABASE discord_archive;
CREATE USER discord_user WITH ENCRYPTED PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE discord_archive TO discord_user;
\c discord_archive
GRANT ALL ON SCHEMA public TO discord_user;
\q
```

> The tables are created automatically on first run. You do not need to run any setup script.

### 3. Install project dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 4. Create a Discord bot

1. Go to [discord.com/developers/applications](https://discord.com/developers/applications)
2. Click **New Application** → give it a name → go to **Bot**
3. Click **Reset Token** and copy it
4. Under **Privileged Gateway Intents**, enable **Message Content Intent**
5. Go to **OAuth2 → URL Generator**, select scopes: `bot`, permissions: `Read Messages`, `Read Message History`
6. Open the generated URL and invite the bot to your server

### 5. Get your channel IDs

1. In Discord: **Settings → Advanced → Developer Mode** (enable it)
2. Right-click any channel → **Copy Channel ID**

### 6. Configure `.env`

```bash
cp .env.example .env
```

Edit `.env`:

```env
DISCORD_TOKEN=your_bot_token_here
CHANNEL_IDS=123456789012345678,987654321098765432

POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DATABASE=discord_archive
POSTGRES_USER=discord_user
POSTGRES_PASSWORD=your_password
```

### 7. Run

```bash
python3 main.py
```

That's it. On first run it archives everything. On subsequent runs it only fetches new messages.

---

## Usage

```bash
# Archive channels from .env
python3 main.py

# Archive specific channels (overrides .env)
python3 main.py --channel 123456789012345678

# Archive multiple channels
python3 main.py --channel 111111111 222222222 333333333

# Show database statistics and exit
python3 main.py --stats

# Start from scratch, ignore previous progress
python3 main.py --no-resume

# Verbose output with timestamps and debug info
python3 main.py --verbose

# Change log level
python3 main.py --log-level DEBUG
```

---

## Configuration reference

All options live in `.env`. See `.env.example` for the full file.

| Variable | Default | Description |
|---|---|---|
| `DISCORD_TOKEN` | — | **Required.** Your bot token |
| `CHANNEL_IDS` | — | **Required.** Comma-separated channel IDs |
| `POSTGRES_HOST` | `localhost` | PostgreSQL host |
| `POSTGRES_PORT` | `5432` | PostgreSQL port |
| `POSTGRES_DATABASE` | `discord_archive` | Database name |
| `POSTGRES_USER` | — | Database user |
| `POSTGRES_PASSWORD` | — | Database password |
| `DOWNLOAD_MEDIA` | `true` | Download attachments to disk |
| `MAX_FILE_SIZE_MB` | `100` | Skip attachments larger than this |
| `BATCH_SIZE` | `100` | Messages per API request (max 100) |
| `RATE_LIMIT_DELAY` | `0.5` | Seconds to wait between batches |
| `SAVE_PROGRESS_EVERY` | `1000` | Checkpoint interval (messages) |
| `RESUME_FROM_LAST` | `true` | Resume from last run |
| `ARCHIVE_PATH` | `./archive_data` | Root folder for media and logs |

---

## How it works

Each run performs two passes per channel, then exits:

1. **Forward sync** — fetches messages newer than the last archived one (catches up with new activity)
2. **Backward sync** — fetches messages older than the oldest archived one (fills historical gaps). Skipped once a channel is fully archived.
3. **Thread sync** — archives active threads. Archived threads are only scanned on the first run (they're frozen by Discord, no new messages).

### What gets stored

- Full message content, sanitized for clean storage (mentions converted to readable form, custom emoji to `:name:`)
- Author, channel, guild metadata
- Thread and reply-chain references
- Reaction counts, pin status, edit timestamps
- Attachments: filename, original URL, MIME type, dimensions, SHA256 checksum, local path

### Attachment downloads

Downloaded files are saved to `archive_data/media/` organized by type:

```
archive_data/
  media/
    images/   ← png, jpg, gif, webp, …
    videos/   ← mp4, mov, webm, …
    files/    ← everything else
  archiver.log
```

---

## Database schema

Connect directly with:

```bash
psql -h localhost -U discord_user -d discord_archive
```

### `messages`

| Column | Type | Description |
|---|---|---|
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
| `timestamp` | TIMESTAMPTZ | Message creation time |
| `edited_timestamp` | TIMESTAMPTZ | Last edit time |
| `thread_id` | BIGINT | Thread ID (if applicable) |
| `thread_name` | TEXT | Thread name |
| `is_thread_starter` | BOOLEAN | Is the message that opened a thread |
| `reference_message_id` | BIGINT | ID of the replied-to message |
| `reference_channel_id` | BIGINT | Channel of the replied-to message |
| `reaction_count` | INTEGER | Total reactions |
| `is_pinned` | BOOLEAN | Pinned message |
| `is_valid` | BOOLEAN | Passed data validation |
| `validation_errors` | TEXT | Validation error details |
| `archived_at` | TIMESTAMPTZ | When this row was inserted |

### `attachments`

| Column | Type | Description |
|---|---|---|
| `id` | SERIAL | Primary key |
| `message_id` | BIGINT | Foreign key → `messages.id` |
| `filename` | TEXT | Original filename |
| `original_url` | TEXT | Discord CDN URL |
| `local_path` | TEXT | Path relative to `ARCHIVE_PATH` |
| `content_type` | TEXT | MIME type |
| `file_extension` | TEXT | File extension |
| `size_bytes` | BIGINT | File size in bytes |
| `width` | INTEGER | Width in pixels (images/videos) |
| `height` | INTEGER | Height in pixels (images/videos) |
| `downloaded` | BOOLEAN | Whether the file was downloaded |
| `download_error` | TEXT | Error message if download failed |
| `checksum` | TEXT | SHA256 hash of the file |

### `archive_progress`

Tracks the state of each channel. Used internally for resume and smart sync.

| Column | Type | Description |
|---|---|---|
| `channel_id` | BIGINT | Primary key |
| `channel_name` | TEXT | Channel name |
| `guild_name` | TEXT | Server name |
| `oldest_message_id` | BIGINT | Oldest archived message ID |
| `newest_message_id` | BIGINT | Newest archived message ID |
| `total_messages` | INTEGER | Archived message count |
| `status` | TEXT | `pending`, `in_progress`, `completed`, `failed` |
| `started_at` | TIMESTAMPTZ | Last run start time |
| `completed_at` | TIMESTAMPTZ | Last run completion time |

### Useful queries

```sql
-- Count messages per channel
SELECT channel_name, COUNT(*) FROM messages GROUP BY channel_name ORDER BY COUNT(*) DESC;

-- Recent messages
SELECT author_name, content, timestamp FROM messages ORDER BY timestamp DESC LIMIT 20;

-- Full-text search
SELECT author_name, content FROM messages WHERE to_tsvector('english', content) @@ plainto_tsquery('hello world');

-- Reply chains
WITH RECURSIVE chain AS (
  SELECT * FROM messages WHERE id = <message_id>
  UNION
  SELECT m.* FROM messages m JOIN chain c ON m.reference_message_id = c.id
)
SELECT * FROM chain ORDER BY timestamp;

-- Database size
SELECT pg_size_pretty(pg_database_size('discord_archive'));
```


