"""CSV and HTML export utilities."""

import csv
import datetime as dt
from typing import List, Tuple

from config import CSV_OUTPUT, HTML_OUTPUT

def export_to_csv(hits: List[Tuple]) -> None:
    """Export hits to CSV file."""
    with open(CSV_OUTPUT, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Jump URL", "Timestamp", "Channel", "Content", "Media URLs", "Emoji", "Reaction Count"])
        
        for hit in hits:
            jump_url, timestamp, channel, content, media_urls, emoji_used, reaction_count = hit
            
            # Clean media URLs
            valid_media_urls = [url for url in media_urls if url and url.strip()]
            media_str = "; ".join(valid_media_urls) if valid_media_urls else ""
            
            # Clean content (empty if no content)
            display_content = content if content and content.strip() else ""
            
            writer.writerow([jump_url, timestamp, channel, display_content, media_str, emoji_used, reaction_count])

def generate_html(hits: List[Tuple]) -> None:
    """Generate interactive HTML page."""
    if not hits:
        return
    
    # Prepare data
    total_messages = len(hits)
    channels = sorted(set(hit[2] for hit in hits))
    emojis_used = list(set(hit[5] for hit in hits))
    emoji_display = ', '.join(emojis_used)
    
    # Process hits for display
    processed_hits = []
    for jump_url, timestamp, channel, content, media_urls, emoji_used, reaction_count in hits:
        try:
            dt_obj = dt.datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            readable_date = dt_obj.strftime("%Y-%m-%d %H:%M")
        except:
            readable_date = timestamp
        
        valid_media_urls = [url for url in media_urls if url and url.strip()]
        message_id = jump_url.split('/')[-1] if '/' in jump_url else 'Unknown'
        
        processed_hits.append({
            'jump_url': jump_url,
            'timestamp': timestamp,
            'readable_date': readable_date,
            'channel': channel,
            'content': content,
            'media_urls': valid_media_urls,
            'emoji_used': emoji_used,
            'reaction_count': reaction_count,
            'message_id': message_id
        })
    
    # Sort by timestamp (newest first)
    processed_hits.sort(key=lambda x: x['timestamp'], reverse=True)
    
    html_content = _generate_html_template(emoji_display, total_messages, channels, processed_hits)
    
    with open(HTML_OUTPUT, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"   ✨ Generated interactive HTML with {len(hits)} messages")

def _generate_html_template(emoji_display: str, total_messages: int, channels: List[str], processed_hits: List[dict]) -> str:
    """Generate the HTML template string."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>My Discord Reacted Messages ({emoji_display})</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            color: #333;
        }}
        
        .container {{ max-width: 1200px; margin: 0 auto; padding: 20px; }}
        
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
        
        .filter-group label {{ font-weight: 600; color: #555; }}
        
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
        
        .message-item:hover {{ background: rgba(102, 126, 234, 0.05); }}
        .message-item:last-child {{ border-bottom: none; }}
        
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
        
        .message-date {{ color: #666; font-size: 14px; }}
        
        .message-content {{
            background: rgba(102, 126, 234, 0.08);
            padding: 15px;
            border-radius: 10px;
            margin-bottom: 15px;
            font-style: italic;
            border-left: 3px solid #667eea;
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
        
        .reaction-emoji {{ margin-right: 4px; }}
        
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
        
        .media-item img {{ cursor: pointer; }}
        .media-item img:hover {{ transform: scale(1.05); }}
        .media-item video:hover {{ transform: scale(1.02); }}
        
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
        
        .emoji {{ font-size: 1.5em; margin: 0 10px; }}
        
        .message-id {{
            color: #999;
            font-size: 11px;
            font-family: 'Courier New', monospace;
        }}
        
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
            .message-header {{ flex-direction: column; align-items: flex-start; gap: 10px; }}
            .filter-group {{ flex-direction: column; align-items: stretch; }}
            .header h1 {{ font-size: 2em; }}
            .media-grid {{ grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)); }}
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
                {''.join(_generate_message_html(hit) for hit in processed_hits)}
            </div>
            <div id="no-results" class="no-results" style="display: none;">
                <p>🔍 No messages found matching your filters</p>
            </div>
        </div>
    </div>
    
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
            
            filteredMessages.sort((a, b) => {{
                if (sortBy === 'newest') return new Date(b.dataset.date) - new Date(a.dataset.date);
                if (sortBy === 'oldest') return new Date(a.dataset.date) - new Date(b.dataset.date);
                if (sortBy === 'channel') return a.dataset.channel.localeCompare(b.dataset.channel);
                return 0;
            }});
            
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
        
        function openModal(src) {{
            document.getElementById('imageModal').style.display = 'block';
            document.getElementById('modalImage').src = src;
        }}
        
        function closeModal() {{
            document.getElementById('imageModal').style.display = 'none';
        }}
        
        window.onclick = function(event) {{
            const modal = document.getElementById('imageModal');
            if (event.target == modal) closeModal();
        }}
    </script>
</body>
</html>"""

def _generate_message_html(hit: dict) -> str:
    """Generate HTML for a single message."""
    content_html = ""
    if hit['content'] and hit['content'].strip():
        content_html = f'''
        <div class="message-content">
            "{hit['content']}"
        </div>
        '''
    
    media_html = ""
    if hit['media_urls']:
        media_items = []
        for url in hit['media_urls']:
            if not url or not url.strip():
                continue
                
            is_video = any(ext in url.lower() for ext in ['.mp4', '.mov', '.webm'])
            badge = '🎥' if is_video else '🖼️'
            
            if is_video:
                media_item = f'''
                <div class="media-item">
                    <video controls style="width: 100%; height: 120px; object-fit: cover;" preload="metadata">
                        <source src="{url}" type="video/mp4">
                        <source src="{url}" type="video/webm">
                        <source src="{url}" type="video/quicktime">
                        Your browser does not support the video tag.
                    </video>
                    <div class="media-badge">{badge}</div>
                </div>
                '''
            else:
                media_item = f'''
                <div class="media-item">
                    <img src="{url}" alt="Media" onclick="openModal(this.src)" 
                         onerror="this.parentElement.style.display='none'" 
                         style="width: 100%; height: 120px; object-fit: cover; cursor: pointer;">
                    <div class="media-badge">{badge}</div>
                </div>
                '''
            media_items.append(media_item)
        
        if media_items:
            media_html = f'''
            <div class="media-grid">
                {''.join(media_items)}
            </div>
            '''
    
    return f'''
    <div class="message-item" data-channel="{hit['channel']}" data-date="{hit['readable_date']}" 
         data-content="{hit['content']}" data-has-media="{'true' if hit['media_urls'] else 'false'}">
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
        
        {content_html}
        {media_html}
        
        <div class="message-id">ID: {hit['message_id']}</div>
    </div>
    '''
