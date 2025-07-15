# Discord Reaction Scanner

A fast, optimized tool to scan Discord servers for messages you've reacted to with specific emojis. Get your data in CSV format and browse it with an interactive HTML interface.

## Features

- 🚀 **Fast & Optimized**: Concurrent scanning with smart rate limiting
- 📊 **Multiple Formats**: Export to CSV and interactive HTML
- 🎯 **Multiple Emojis**: Search for multiple reaction types at once
- 🔄 **Resumable**: Interrupted scans can be resumed
- 📱 **Responsive**: Mobile-friendly HTML interface
- 🎥 **Media Support**: Proper handling of images and videos

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Bot
Create a `.env` file:
```env
DISCORD_TOKEN=your_bot_token_here
TARGET_USER_ID=123456789012345678
EMOJI=😂,🤣,😆
```

### 3. Run
```bash
python main.py
```

## Configuration Options

| Variable | Description | Example |
|----------|-------------|---------|
| `DISCORD_TOKEN` | Your Discord bot token | `your_token_here` |
| `TARGET_USER_ID` | Your Discord user ID | `123456789012345678` |
| `EMOJI` | Emoji(s) to search for | `😂` or `😂,🤣,😆` |
| `FILTER_CHANNEL_ID` | Scan only specific channel (optional) | `123456789012345678` |
| `CUTOFF` | Ignore messages before this date (optional) | `2024-01-01T00:00:00+00:00` |
| `BATCH_SIZE` | Messages per batch (performance) | `100` |
| `MAX_CONCURRENT_CHANNELS` | Concurrent channel limit | `3` |
| `RATE_LIMIT_DELAY` | Delay between batches in seconds | `0.5` |

## Getting Your Discord User ID

1. Enable Developer Mode in Discord (Settings → Advanced → Developer Mode)
2. Right-click your username and select "Copy User ID"

## Creating a Discord Bot

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Create a new application
3. Go to "Bot" section and create a bot
4. Copy the token to your `.env` file
5. Invite the bot to your server with "Read Message History" permission

## Output Files

- `my_reacted_messages.csv` - Raw data in spreadsheet format
- `my_reacted_messages.html` - Interactive web interface
- `scan_progress.json` - Progress file (auto-deleted when complete)

## Project Structure

```
discord-bot/
├── main.py                    # Entry point
├── config.py                  # Configuration loader
├── requirements.txt           # Dependencies
├── core/
│   ├── bot.py                # Main bot client
│   └── scanner.py            # Channel scanning logic
└── utils/
    ├── export.py             # CSV/HTML export
    ├── message_processor.py  # Message processing
    └── progress.py           # Progress management
```

## Performance Tips

- Increase `MAX_CONCURRENT_CHANNELS` for faster scanning (but watch rate limits)
- Decrease `RATE_LIMIT_DELAY` for speed (increase if you hit rate limits)
- Use `FILTER_CHANNEL_ID` to scan specific channels only
- Set `CUTOFF` to limit scan timeframe

## Troubleshooting

- **Permission errors**: Make sure bot has "Read Message History" permission
- **Rate limit errors**: Increase `RATE_LIMIT_DELAY` or decrease `MAX_CONCURRENT_CHANNELS`
- **Large servers**: Use `FILTER_CHANNEL_ID` to scan specific channels
- **Old messages**: Set `CUTOFF` to reduce scan scope
