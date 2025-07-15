#!/usr/bin/env python3
"""
run.py – Crawl Discord text channels for every message *you* reacted to with a
specific emoji and dump the result to **my_reacted_messages.csv**.

New in this version
-------------------
* **Channel filter** – set *one* of these variables in your `.env` to limit the
  sweep to a single channel:

    FILTER_CHANNEL_ID=123456789012345678      # precise, recommended
    FILTER_CHANNEL_NAME=⚡┃général             # falls back to name match

  Leave both unset to scan every text channel the bot can read (previous
  behaviour).

Quick‑start
===========
1.  `.env` in the *same* folder:

        DISCORD_TOKEN=your‑bot‑token‑here
        TARGET_USER_ID=123456789012345678
        EMOJI=😂                   # or <:custom:emoji_id> or multiple: 😂,🤣,😆
        # Scan only one channel (choose one of the two lines below)
        FILTER_CHANNEL_ID=123456789012345678
        #FILTER_CHANNEL_NAME=⚡┃général
        # Optional – ignore messages older than this ISO‑8601 date
        CUTOFF=2024-01-01T00:00:00+00:00

2.  Install deps once:

        pip install python-dotenv "discord.py>=2.4" tqdm

3.  Run it:

        python run.py

   One **tqdm** bar per scanned channel will show progress; each closes with a
   concise summary.  When finished a CSV appears in the same folder.
"""

import os
import csv
import datetime as dt
import asyncio
import json
from typing import Optional, Set

from dotenv import load_dotenv
from tqdm import tqdm
import discord

# ---------------------------------------------------------------------------
# 1.  Load configuration from .env
# ---------------------------------------------------------------------------
load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
TARGET_USER_ID = int(os.getenv("TARGET_USER_ID"))
EMOJI_RAW = os.getenv("EMOJI")
CUTOFF_RAW = os.getenv("CUTOFF")
FILTER_CHANNEL_ID = os.getenv("FILTER_CHANNEL_ID")

if not TOKEN or not TARGET_USER_ID or not EMOJI_RAW:
    raise RuntimeError("DISCORD_TOKEN, TARGET_USER_ID and EMOJI must be set in .env")

# Support multiple emojis - split by comma if provided
EMOJIS = [emoji.strip() for emoji in EMOJI_RAW.split(',')]
print(f"🎯 Searching for reactions: {', '.join(EMOJIS)}")

CUTOFF: dt.datetime | None = dt.datetime.fromisoformat(CUTOFF_RAW) if CUTOFF_RAW else None
FILTER_CHANNEL_ID_INT = int(FILTER_CHANNEL_ID) if FILTER_CHANNEL_ID and FILTER_CHANNEL_ID.isdigit() else None

# Performance settings
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "100"))  # Messages to process in one batch
MAX_CONCURRENT_CHANNELS = int(os.getenv("MAX_CONCURRENT_CHANNELS", "3"))  # Concurrent channel processing
RATE_LIMIT_DELAY = float(os.getenv("RATE_LIMIT_DELAY", "0.5"))  # Delay between batches (seconds)
RESUME_FILE = "scan_progress.json"  # For resuming interrupted scans

# ---------------------------------------------------------------------------
# 2.  Discord client setup
# ---------------------------------------------------------------------------
intents = discord.Intents.none()
intents.message_content = True
intents.guild_messages = True
intents.guild_reactions = True
intents.guilds = True

client = discord.Client(intents=intents)

hits: list[tuple[str, str, str, str, list[str], str, int]] = []  # (jump_url, timestamp, channel_name, content, media_urls, emoji_used, reaction_count)
processed_channels: Set[int] = set()  # Track completed channels for resumability

# ---------------------------------------------------------------------------
# 3.  Progress saving/loading for resumability
# ---------------------------------------------------------------------------

def save_progress():
    """Save current progress to resume if interrupted."""
    progress = {
        "hits": hits,
        "processed_channels": list(processed_channels),
        "timestamp": dt.datetime.now().isoformat()
    }
    with open(RESUME_FILE, "w", encoding="utf-8") as f:
        json.dump(progress, f, indent=2)

def load_progress() -> bool:
    """Load previous progress if available. Returns True if progress was loaded."""
    global hits, processed_channels
    try:
        with open(RESUME_FILE, "r", encoding="utf-8") as f:
            progress = json.load(f)
        hits = progress.get("hits", [])
        processed_channels = set(progress.get("processed_channels", []))
        print(f"📁 Resumed from previous scan: {len(hits)} hits, {len(processed_channels)} channels completed")
        return True
    except FileNotFoundError:
        return False
    except json.JSONDecodeError:
        print("⚠️  Corrupted progress file, starting fresh")
        return False

def cleanup_progress():
    """Remove progress file after successful completion."""
    try:
        os.remove(RESUME_FILE)
    except FileNotFoundError:
        pass

def generate_interactive_html(hits: list[tuple[str, str, str, str, list[str], str, int]], output_path: str):
    """Generate an interactive HTML page to browse the reacted messages."""
    
    # Prepare data for the HTML template
    total_messages = len(hits)
    channels = list(set(hit[2] for hit in hits))
    channels.sort()
    
    # Get all emojis used
    emojis_used = list(set(hit[5] for hit in hits))
    emoji_display = ', '.join(emojis_used)
    
    # Convert timestamps to readable format and sort by date
    processed_hits = []
    for jump_url, timestamp, channel, content, media_urls, emoji_used, reaction_count in hits:
        try:
            dt_obj = dt.datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            readable_date = dt_obj.strftime("%Y-%m-%d %H:%M")  # Removed seconds
            # Filter out None values from media_urls
            valid_media_urls = [url for url in media_urls if url is not None and url.strip()]
            processed_hits.append({
                'jump_url': jump_url,
                'timestamp': timestamp,
                'readable_date': readable_date,
                'channel': channel,
                'content': content,
                'media_urls': valid_media_urls,
                'emoji_used': emoji_used,
                'reaction_count': reaction_count,
                'message_id': jump_url.split('/')[-1] if '/' in jump_url else 'Unknown'
            })
        except:
            # Filter out None values from media_urls even in exception case
            valid_media_urls = [url for url in media_urls if url is not None and url.strip()]
            processed_hits.append({
                'jump_url': jump_url,
                'timestamp': timestamp,
                'readable_date': timestamp,
                'channel': channel,
                'content': content,
                'media_urls': valid_media_urls,
                'emoji_used': emoji_used,
                'reaction_count': reaction_count,
                'message_id': jump_url.split('/')[-1] if '/' in jump_url else 'Unknown'
            })
    
    # Sort by timestamp (newest first)
    processed_hits.sort(key=lambda x: x['timestamp'], reverse=True)
    
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>My Discord Reacted Messages ({emoji_display})</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            color: #333;
        }}
        
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
        }}
        
        .header {{
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 20px;
            padding: 30px;
            margin-bottom: 30px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
            text-align: center;
        }}
        
        .header h1 {{
            font-size: 2.5em;
            margin-bottom: 10px;
            background: linear-gradient(45deg, #667eea, #764ba2);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
        }}
        
        .controls {{
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
        }}
        
        .filter-group {{
            display: flex;
            gap: 15px;
            align-items: center;
            flex-wrap: wrap;
        }}
        
        .filter-group label {{
            font-weight: 600;
            color: #555;
        }}
        
        .filter-group input, .filter-group select {{
            padding: 10px 15px;
            border: 2px solid #e1e5e9;
            border-radius: 10px;
            font-size: 14px;
            transition: all 0.3s ease;
        }}
        
        .filter-group input:focus, .filter-group select:focus {{
            outline: none;
            border-color: #667eea;
            box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
        }}
        
        .messages-container {{
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            overflow: hidden;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
        }}
        
        .message-item {{
            padding: 20px;
            border-bottom: 1px solid #f0f0f0;
            transition: all 0.3s ease;
        }}
        
        .message-item:hover {{
            background: rgba(102, 126, 234, 0.05);
        }}
        
        .message-item:last-child {{
            border-bottom: none;
        }}
        
        .message-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 15px;
        }}
        
        .message-meta {{
            display: flex;
            align-items: center;
            gap: 10px;
        }}
        
        .message-channel {{
            display: inline-block;
            background: #667eea;
            color: white;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
        }}
        
        .message-date {{
            color: #666;
            font-size: 14px;
        }}
        
        .message-content {{
            background: rgba(102, 126, 234, 0.08);
            padding: 15px;
            border-radius: 10px;
            margin-bottom: 15px;
            font-style: italic;
            border-left: 3px solid #667eea;
        }}
        
        .message-content.empty {{
            display: none;
        }}
        
        .reaction-info {{
            display: inline-flex;
            align-items: center;
            background: rgba(102, 126, 234, 0.1);
            padding: 4px 8px;
            border-radius: 15px;
            font-size: 12px;
            margin-left: 10px;
        }}
        
        .reaction-emoji {{
            margin-right: 4px;
        }}
        
        .media-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
            gap: 10px;
            margin-bottom: 15px;
        }}
        
        .media-item {{
            position: relative;
            border-radius: 8px;
            overflow: hidden;
            background: #f5f5f5;
        }}
        
        .media-item img, .media-item video {{
            width: 100%;
            height: 120px;
            object-fit: cover;
            transition: transform 0.3s ease;
            border-radius: 8px;
        }}
        
        .media-item img {{
            cursor: pointer;
        }}
        
        .media-item img:hover {{
            transform: scale(1.05);
        }}
        
        .media-item video:hover {{
            transform: scale(1.02);
        }}
        
        .media-badge {{
            position: absolute;
            top: 5px;
            right: 5px;
            background: rgba(0, 0, 0, 0.7);
            color: white;
            padding: 2px 6px;
            border-radius: 10px;
            font-size: 10px;
        }}
        
        .jump-button {{
            background: linear-gradient(45deg, #667eea, #764ba2);
            color: white;
            padding: 12px 24px;
            border: none;
            border-radius: 25px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s ease;
            text-decoration: none;
            display: inline-block;
        }}
        
        .jump-button:hover {{
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4);
        }}
        
        .no-results {{
            text-align: center;
            padding: 60px;
            color: #666;
            font-size: 18px;
        }}
        
        .emoji {{
            font-size: 1.5em;
            margin: 0 10px;
        }}
        
        .message-id {{
            color: #999;
            font-size: 11px;
            font-family: 'Courier New', monospace;
        }}
        
        /* Modal for full-size images */
        .modal {{
            display: none;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background-color: rgba(0, 0, 0, 0.9);
        }}
        
        .modal-content {{
            margin: auto;
            display: block;
            width: 80%;
            max-width: 700px;
            max-height: 80%;
            object-fit: contain;
        }}
        
        .close {{
            position: absolute;
            top: 15px;
            right: 35px;
            color: #f1f1f1;
            font-size: 40px;
            font-weight: bold;
            cursor: pointer;
        }}
        
        @media (max-width: 768px) {{
            .message-header {{
                flex-direction: column;
                align-items: flex-start;
                gap: 10px;
            }}
            
            .filter-group {{
                flex-direction: column;
                align-items: stretch;
            }}
            
            .header h1 {{
                font-size: 2em;
            }}
            
            .media-grid {{
                grid-template-columns: repeat(auto-fill, minmax(100px, 1fr));
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1><span class="emoji">{emoji_display}</span> My Discord Reactions <span class="emoji">{emoji_display}</span></h1>
            <p>{total_messages} messages I reacted to with {emoji_display}</p>
        </div>
        
        <div class="controls">
            <div class="filter-group">
                <label for="search">🔍 Search:</label>
                <input type="text" id="search" placeholder="Search by channel, date, or content...">
                
                <label for="channel-filter">📁 Channel:</label>
                <select id="channel-filter">
                    <option value="">All Channels</option>
                    {''.join(f'<option value="{channel}">{channel}</option>' for channel in channels)}
                </select>
                
                <label for="sort-order">📅 Sort:</label>
                <select id="sort-order">
                    <option value="newest">Newest First</option>
                    <option value="oldest">Oldest First</option>
                    <option value="channel">By Channel</option>
                </select>
                
                <label for="media-filter">🖼️ Media:</label>
                <select id="media-filter">
                    <option value="">All Messages</option>
                    <option value="with-media">With Media Only</option>
                    <option value="text-only">Text Only</option>
                </select>
            </div>
        </div>
        
        <div class="messages-container">
            <div id="messages-list">
                {''.join(f'''
                <div class="message-item" data-channel="{hit['channel']}" data-date="{hit['readable_date']}" data-content="{hit['content']}" data-has-media="{'true' if hit['media_urls'] else 'false'}">
                    <div class="message-header">
                        <div class="message-meta">
                            <div class="message-channel">#{hit['channel']}</div>
                            <div class="message-date">📅 {hit['readable_date']}</div>
                            <div class="reaction-info">
                                <span class="reaction-emoji">{hit['emoji_used']}</span>
                                <span>{hit['reaction_count']}</span>
                            </div>
                        </div>
                        <a href="{hit['jump_url']}" target="_blank" class="jump-button">🔗 Open Message</a>
                    </div>
                    
                    {f'''
                    <div class="message-content">
                        "{hit['content']}"
                    </div>
                    ''' if hit['content'] and hit['content'].strip() else ''}
                    
                    {f'''
                    <div class="media-grid">
                        {''.join(f"""
                        <div class="media-item">
                            {
                                f'''<video controls style="width: 100%; height: 120px; object-fit: cover;" preload="metadata">
                                    <source src="{url}" type="video/mp4">
                                    <source src="{url}" type="video/webm">
                                    <source src="{url}" type="video/quicktime">
                                    Your browser does not support the video tag.
                                </video>''' 
                                if any(ext in url.lower() for ext in ['.mp4', '.mov', '.webm']) 
                                else f'<img src="{url}" alt="Media" onclick="openModal(this.src)" onerror="this.parentElement.style.display=\'none\'" style="width: 100%; height: 120px; object-fit: cover; cursor: pointer;">'
                            }
                            <div class="media-badge">{'🎥' if any(ext in url.lower() for ext in ['.mp4', '.mov', '.webm']) else '🖼️'}</div>
                        </div>
                        """ for url in hit['media_urls'] if url and url.strip())}
                    </div>
                    ''' if hit['media_urls'] else ''}
                    
                    <div class="message-id">ID: {hit['message_id']}</div>
                </div>
                ''' for hit in processed_hits)}
            </div>
            <div id="no-results" class="no-results" style="display: none;">
                <p>🔍 No messages found matching your filters</p>
            </div>
        </div>
    </div>
    
    <!-- Modal for full-size images -->
    <div id="imageModal" class="modal">
        <span class="close" onclick="closeModal()">&times;</span>
        <img class="modal-content" id="modalImage">
    </div>
    
    <script>
        const searchInput = document.getElementById('search');
        const channelFilter = document.getElementById('channel-filter');
        const sortOrder = document.getElementById('sort-order');
        const mediaFilter = document.getElementById('media-filter');
        const messagesList = document.getElementById('messages-list');
        const noResults = document.getElementById('no-results');
        
        let allMessages = Array.from(document.querySelectorAll('.message-item'));
        
        function filterAndSortMessages() {{
            const searchTerm = searchInput.value.toLowerCase();
            const selectedChannel = channelFilter.value;
            const sortBy = sortOrder.value;
            const mediaFilterValue = mediaFilter.value;
            
            // Filter messages
            let filteredMessages = allMessages.filter(msg => {{
                const channelMatch = !selectedChannel || msg.dataset.channel === selectedChannel;
                const searchMatch = !searchTerm || 
                    msg.dataset.channel.toLowerCase().includes(searchTerm) ||
                    msg.dataset.date.toLowerCase().includes(searchTerm) ||
                    msg.dataset.content.toLowerCase().includes(searchTerm);
                
                const mediaMatch = mediaFilterValue === '' || 
                    (mediaFilterValue === 'with-media' && msg.dataset.hasMedia === 'true') ||
                    (mediaFilterValue === 'text-only' && msg.dataset.hasMedia === 'false');
                
                return channelMatch && searchMatch && mediaMatch;
            }});
            
            // Sort messages
            filteredMessages.sort((a, b) => {{
                if (sortBy === 'newest') {{
                    return new Date(b.dataset.date) - new Date(a.dataset.date);
                }} else if (sortBy === 'oldest') {{
                    return new Date(a.dataset.date) - new Date(b.dataset.date);
                }} else if (sortBy === 'channel') {{
                    return a.dataset.channel.localeCompare(b.dataset.channel);
                }}
                return 0;
            }});
            
            // Clear and repopulate
            messagesList.innerHTML = '';
            
            if (filteredMessages.length === 0) {{
                noResults.style.display = 'block';
            }} else {{
                noResults.style.display = 'none';
                filteredMessages.forEach(msg => messagesList.appendChild(msg));
            }}
        }}
        
        searchInput.addEventListener('input', filterAndSortMessages);
        channelFilter.addEventListener('change', filterAndSortMessages);
        sortOrder.addEventListener('change', filterAndSortMessages);
        mediaFilter.addEventListener('change', filterAndSortMessages);
        
        // Modal functions
        function openModal(src) {{
            document.getElementById('imageModal').style.display = 'block';
            document.getElementById('modalImage').src = src;
        }}
        
        function closeModal() {{
            document.getElementById('imageModal').style.display = 'none';
        }}
        
        // Close modal when clicking outside
        window.onclick = function(event) {{
            const modal = document.getElementById('imageModal');
            if (event.target == modal) {{
                closeModal();
            }}
        }}
    </script>
</body>
</html>"""

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"   ✨ Generated interactive HTML with {len(hits)} messages")

# ---------------------------------------------------------------------------
# 4.  Optimized helpers
# ---------------------------------------------------------------------------

def channel_is_target(ch: discord.TextChannel) -> bool:
    """Return True if this channel should be scanned under filter settings."""
    if FILTER_CHANNEL_ID_INT:
        return ch.id == FILTER_CHANNEL_ID_INT
    return True  # no filter

async def check_user_reacted(reaction: discord.Reaction, target_user_id: int) -> bool:
    """Efficiently check if target user reacted with this emoji."""
    # Optimization: Use reaction.users() with limit=None but break early
    try:
        async for user in reaction.users(limit=None):
            if user.id == target_user_id:
                return True
        return False
    except (discord.Forbidden, discord.HTTPException):
        return False

async def process_message_batch(messages: list[discord.Message], target_emoji: str, target_user_id: int, channel_name: str) -> int:
    """Process a batch of messages efficiently."""
    found_in_batch = 0
    
    for msg in messages:
        # Quick filter: only check messages that have reactions
        if not msg.reactions:
            continue
            
        # Look for our target emoji specifically
        target_reaction = None
        for reaction in msg.reactions:
            if str(reaction.emoji) == target_emoji:
                target_reaction = reaction
                break
        
        if target_reaction and await check_user_reacted(target_reaction, target_user_id):
            hits.append((msg.jump_url, msg.created_at.isoformat(), channel_name))
            found_in_batch += 1
    
    return found_in_batch

async def process_message_batch_with_progress(messages: list[discord.Message], target_emojis: list[str], target_user_id: int, channel_name: str, progress_bar: tqdm) -> int:
    """Process a batch of messages efficiently with progress bar updates."""
    found_in_batch = 0
    
    for msg in messages:
        # Quick filter: only check messages that have reactions
        if not msg.reactions:
            progress_bar.update(1)
            continue
            
        # Look for any of our target emojis
        for target_emoji in target_emojis:
            target_reaction = None
            for reaction in msg.reactions:
                if str(reaction.emoji) == target_emoji:
                    target_reaction = reaction
                    break
            
            if target_reaction and await check_user_reacted(target_reaction, target_user_id):
                # Extract message content (truncate if too long)
                content = msg.content[:200] + "..." if len(msg.content) > 200 else msg.content
                if not content.strip():
                    content = ""  # Empty instead of "[No text content]"
                
                # Extract media URLs (images, videos, etc.)
                media_urls = []
                
                # Check attachments
                for attachment in msg.attachments:
                    if any(attachment.filename.lower().endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.webp', '.mp4', '.mov', '.webm']):
                        media_urls.append(attachment.url)
                
                # Check embeds for images/videos
                for embed in msg.embeds:
                    if embed.image and embed.image.url:
                        media_urls.append(embed.image.url)
                    if embed.video and embed.video.url:
                        media_urls.append(embed.video.url)
                    if embed.thumbnail and embed.thumbnail.url:
                        media_urls.append(embed.thumbnail.url)
                
                # Get reaction count for this emoji
                reaction_count = target_reaction.count
                
                # Simplified timestamp (remove seconds and microseconds)
                simplified_timestamp = msg.created_at.replace(second=0, microsecond=0).isoformat()
                
                hits.append((msg.jump_url, simplified_timestamp, channel_name, content, media_urls, target_emoji, reaction_count))
                found_in_batch += 1
                # Update description to show when we find a match
                progress_bar.set_postfix({"Found": f"+{found_in_batch}"})
                break  # Don't double-count if user reacted with multiple target emojis
        
        progress_bar.update(1)
    
    return found_in_batch

# ---------------------------------------------------------------------------
# 5.  Optimized channel scanner with batching and rate limiting
# ---------------------------------------------------------------------------
async def scan_channel(ch: discord.TextChannel, semaphore: asyncio.Semaphore):
    """Scan a channel with optimized batching and rate limiting."""
    async with semaphore:  # Limit concurrent channel processing
        # Skip if already processed (for resumability)
        if ch.id in processed_channels:
            print(f"⏭️  {ch.guild.name}/#{ch.name}: already processed (skipped)")
            return

        # Quick check if channel has any messages in our timeframe
        try:
            first_msg = None
            async for msg in ch.history(limit=1, oldest_first=True, after=CUTOFF):
                first_msg = msg
                break
            
            if not first_msg:
                print(f"📭 {ch.guild.name}/#{ch.name}: no messages in timeframe")
                processed_channels.add(ch.id)
                return
        except (discord.Forbidden, discord.HTTPException):
            print(f"🚫 {ch.guild.name}/#{ch.name}: no permission (skipped)")
            return

        scanned = found = 0
        batch = []
        batch_count = 0
        
        print(f"🔍 Starting scan: {ch.guild.name}/#{ch.name}")

        try:
            async for msg in ch.history(limit=None, oldest_first=True, after=CUTOFF):
                batch.append(msg)
                scanned += 1

                # Process in batches with individual progress bars
                if len(batch) >= BATCH_SIZE:
                    batch_count += 1
                    
                    # Progress bar for this specific batch
                    with tqdm(
                        total=len(batch), 
                        unit="msg", 
                        desc=f"  Batch {batch_count} ({scanned-BATCH_SIZE+1}-{scanned})",
                        leave=False,
                        ncols=80
                    ) as batch_bar:
                        found_in_batch = await process_message_batch_with_progress(
                            batch, EMOJIS, TARGET_USER_ID, ch.name, batch_bar
                        )
                        found += found_in_batch
                    
                    print(f"    ✓ Batch {batch_count}: {len(batch)} messages → {found_in_batch} matches")
                    batch.clear()
                    
                    # Rate limiting: small delay between batches
                    await asyncio.sleep(RATE_LIMIT_DELAY)
                    
                    # Save progress periodically
                    if batch_count % 10 == 0:
                        save_progress()
                        print(f"    💾 Progress saved (Total: {scanned:,} scanned, {found} found)")

            # Process remaining messages in the last batch
            if batch:
                batch_count += 1
                with tqdm(
                    total=len(batch), 
                    unit="msg", 
                    desc=f"  Final batch ({scanned-len(batch)+1}-{scanned})",
                    leave=False,
                    ncols=80
                ) as batch_bar:
                    found_in_batch = await process_message_batch_with_progress(
                        batch, EMOJIS, TARGET_USER_ID, ch.name, batch_bar
                    )
                    found += found_in_batch
                print(f"    ✓ Final batch: {len(batch)} messages → {found_in_batch} matches")

            processed_channels.add(ch.id)
            print(f"✅ {ch.guild.name}/#{ch.name}: COMPLETE - {scanned:,} messages scanned, {found} matches found")
            print()

        except discord.Forbidden:
            print(f"🚫 {ch.guild.name}/#{ch.name}: no permission (skipped)")

        except discord.HTTPException as e:
            print(f"⚠️  {ch.guild.name}/#{ch.name}: HTTP error {e}")
            # Don't mark as processed if there was an error
            processed_channels.discard(ch.id)

# ---------------------------------------------------------------------------
# 6.  Entry point with concurrent processing
# ---------------------------------------------------------------------------
@client.event
async def on_ready():
    print(f"Logged in as {client.user} (id={client.user.id})\n")
    
    # Load previous progress if available
    resumed = load_progress()
    if resumed:
        print()

    # Create semaphore to limit concurrent channel processing
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_CHANNELS)
    
    all_tasks = []
    total_channels = 0

    for guild in client.guilds:
        targets = [ch for ch in guild.text_channels if channel_is_target(ch)]
        if not targets:
            continue
            
        print(f"=== {guild.name} ===")
        
        # Create tasks for concurrent processing
        for ch in targets:
            if ch.id not in processed_channels:  # Skip already processed channels
                task = asyncio.create_task(scan_channel(ch, semaphore))
                all_tasks.append(task)
                total_channels += 1

    if all_tasks:
        print(f"🚀 Processing {total_channels} channels with up to {MAX_CONCURRENT_CHANNELS} concurrent...")
        print(f"⚙️  Settings: batch_size={BATCH_SIZE}, rate_limit_delay={RATE_LIMIT_DELAY}s")
        print()
        
        # Process all channels concurrently (with semaphore limiting)
        await asyncio.gather(*all_tasks, return_exceptions=True)
        
        # Save final progress
        save_progress()
    else:
        print("✅ All channels already processed!")

    # Write results to CSV
    csv_path = "my_reacted_messages.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Jump URL", "Timestamp", "Channel", "Content", "Media URLs", "Emoji", "Reaction Count"])
        for hit in hits:
            jump_url, timestamp, channel, content, media_urls, emoji_used, reaction_count = hit
            # Filter out None values and join with semicolon
            valid_media_urls = [url for url in media_urls if url is not None and url.strip()]
            media_str = "; ".join(valid_media_urls) if valid_media_urls else ""
            # Show empty content as blank instead of "[Empty]"
            display_content = content if content and content.strip() else ""
            writer.writerow([jump_url, timestamp, channel, display_content, media_str, emoji_used, reaction_count])

    # Generate interactive HTML page
    html_path = "my_reacted_messages.html"
    generate_interactive_html(hits, html_path)

    print(f"\n🎉 Finished – {len(hits)} total matches written to:")
    print(f"   📄 CSV: {csv_path}")
    print(f"   🌐 Interactive HTML: {html_path}")
    print(f"   💡 Open {html_path} in your browser to view messages interactively!")
    
    # Clean up progress file on successful completion
    cleanup_progress()
    
    await client.close()


if __name__ == "__main__":
    client.run(TOKEN)
