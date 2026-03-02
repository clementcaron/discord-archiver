# Discord Channel Archiver

Archive Discord channel messages, attachments, threads, and reply chains into a local database.

---

## Quick Start (Recommended)

Run the automated installer to set up your environment, dependencies, and configuration in one go:

```bash
chmod +x install.sh
./install.sh
```

---

## Manual Installation

If you prefer to set things up yourself:

### 1. Install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure

1. Copy the example environment file:
   ```bash
   cp .env.example .env
   ```
2. Edit `.env` with your **Discord Bot Token** and **Channel IDs**.
   *By default, the archiver uses **SQLite** and stores data in `./archive_data/`.*

### 3. Setup & Run

```bash
# Initialize database
python3 scripts/setup.py

# Start archiving
python3 main.py
```

---

## Docker Support

You can run the archiver using Docker, which is great for cloud deployments and scheduled tasks.

### 1. Build and Start

```bash
# Build the image and start the container
docker compose up -d --build
```

### 2. View Logs

```bash
docker logs -f discord-archiver
```

### 3. Stop the container

```bash
docker compose down
```

---

## Automation & Cloud

To run the archiver daily on a cloud server using Docker:

1. **Setup Cron:**
   Open your crontab:
   ```bash
   crontab -e
   ```

2. **Add Cron Job:**
   Add this line to run it every day at 3:00 AM (adjust path to your project):
   ```bash
   0 3 * * * cd /path/to/discord-bot && docker compose run --rm archiver
   ```

---

## Usage

```bash
# Archive channels configured in .env
python3 main.py

# Archive specific channels (overrides .env)
python3 main.py --channel 123456789012345678

# Show archive statistics
python3 main.py --stats

# Full command list
python3 main.py --help
```

---

## Configuration Reference

Main settings in `.env`:

| Variable | Default | Description |
|---|---|---|
| `DISCORD_TOKEN` | — | **Required.** Your bot token |
| `CHANNEL_IDS` | — | **Required.** Comma-separated channel IDs |
| `DB_TYPE` | `sqlite` | Database backend (`sqlite` or `postgres`) |
| `DOWNLOAD_MEDIA` | `true` | Download attachments to disk |
| `ARCHIVE_PATH` | `./archive_data` | Storage location for files and logs |

For advanced PostgreSQL configuration and deep dives into the data format, see [**database/README.md**](database/README.md).

---

## Storage Structure

```
archive_data/
  media/
    images/   ← Downloaded photos
    videos/   ← Downloaded videos
    files/    ← Documents, etc.
  discord_archiver.db  ← SQLite database (if used)
  archiver.log         ← Detailed logs
```

---

## Migrating from PostgreSQL to SQLite (and vice versa)

If you were already using the Postgres version and want to switch to the new SQLite default:

1. Ensure `DB_TYPE=sqlite` is set in your `.env`.
2. Run the migration script:
   ```bash
   python3 scripts/migrate.py --from postgres --to sqlite
   ```
   Or to migrate from SQLite to Postgres:
   ```bash
   python3 scripts/migrate.py --from sqlite --to postgres
   ```
3. Once verified, you can safely remove your PostgreSQL instance.
