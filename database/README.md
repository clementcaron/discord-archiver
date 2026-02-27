# Database Documentation

This document describes the database structure and how to interact with the archived data.

## Supported Backends

The Discord Archiver supports two database backends:
1.  **SQLite** (Default): Stores everything in a single `.db` file. Recommended for most users.
2.  **PostgreSQL**: Recommended for high-volume archiving or when multi-user access is needed.

---

## How to access your database

### SQLite

The default database file is located at `archive_data/discord_archiver.db`.

```bash
# Open interactive shell
sqlite3 archive_data/discord_archiver.db

# Quick stats check
sqlite3 archive_data/discord_archiver.db "SELECT COUNT(*) FROM messages"
```

### PostgreSQL

If you have configured the bot to use PostgreSQL in your `.env`:

```bash
# Connect using psql
psql -h localhost -U discord_user -d discord_archive
```

---

## Database Schema

### `messages`

Stores the content and metadata for every archived message.

| Column | Description |
|---|---|
| `id` | Discord message ID (Primary Key) |
| `channel_id` | Channel ID |
| `channel_name` | Channel name |
| `guild_id` | Server ID |
| `guild_name` | Server name |
| `author_id` | User ID |
| `author_name` | Username |
| `author_display_name` | Display name |
| `content` | Message text (sanitized) |
| `content_length` | Character count |
| `has_media` | Boolean (has attachments) |
| `has_links` | Boolean (contains URLs) |
| `timestamp` | Message creation time |
| `edited_timestamp` | Last edit time |
| `thread_id` | Thread ID (if applicable) |
| `thread_name` | Thread name |
| `is_thread_starter` | Is the message that opened a thread |
| `reference_message_id` | ID of the replied-to message |
| `reference_channel_id` | Channel of the replied-to message |
| `reaction_count` | Total reactions |
| `is_pinned` | Pinned message status |
| `is_valid` | Passed data validation |
| `validation_errors` | Validation error details |
| `archived_at` | When this row was inserted |

### `attachments`

Stores metadata for downloaded or skipped attachments.

| Column | Description |
|---|---|
| `id` | Primary Key (Autoincrement) |
| `message_id` | Foreign Key → `messages.id` |
| `filename` | Original filename |
| `original_url` | Discord CDN URL |
| `local_path` | Path relative to archive folder |
| `content_type` | MIME type |
| `file_extension` | File extension |
| `size_bytes` | File size in bytes |
| `width` | Width in pixels (images/videos) |
| `height` | Height in pixels (images/videos) |
| `downloaded` | Boolean (success/skip) |
| `download_error` | Error message if failed |
| `checksum` | SHA256 hash of the file |

### `archive_progress`

Internal table used to track archiving state for each channel.

| Column | Description |
|---|---|
| `channel_id` | Discord Channel ID |
| `channel_name` | Channel name |
| `guild_name` | Server name |
| `oldest_message_id` | Oldest archived message ID |
| `newest_message_id` | Newest archived message ID |
| `total_messages` | Total count archived |
| `status` | `pending`, `in_progress`, `completed`, `failed` |
| `started_at` | Last run start time |
| `completed_at` | Last run completion time |

---

## Useful Queries

### General Statistics
```sql
-- Count messages per channel
SELECT channel_name, COUNT(*) 
FROM messages 
GROUP BY channel_name 
ORDER BY COUNT(*) DESC;

-- Total messages and attachments
SELECT 
    (SELECT COUNT(*) FROM messages) as msg_count,
    (SELECT COUNT(*) FROM attachments) as att_count;
```

### Content Analysis
```sql
-- Most active authors
SELECT author_name, COUNT(*) 
FROM messages 
GROUP BY author_name 
ORDER BY COUNT(*) DESC 
LIMIT 10;

-- Search for keyword (SQLite version)
SELECT author_name, content 
FROM messages 
WHERE content LIKE '%keyword%' 
LIMIT 20;
```

### Database Size
- **SQLite**: Just check the file size of `archive_data/discord_archiver.db`.
- **PostgreSQL**: `SELECT pg_size_pretty(pg_database_size('discord_archive'));`
