"""CSV and HTML export utilities."""

import csv
import datetime as dt
import json
from typing import List, Tuple

import config

def export_to_csv(hits: List[Tuple]) -> None:
    """Export hits to CSV file."""
    with open(config.CSV_OUTPUT, "w", newline="", encoding="utf-8") as f:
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
    """Generate interactive HTML page with dynamic loading."""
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
    
    # Embed data directly in HTML for offline use
    json_data = {
        'messages': processed_hits,
        'total': total_messages,
        'channels': channels,
        'emojis': emoji_display
    }
    
    # Also save as separate JSON file for potential future use
    with open(config.JSON_OUTPUT, 'w', encoding='utf-8') as f:
        json.dump(json_data, f, ensure_ascii=False)
    
    html_content = _generate_dynamic_html_template(emoji_display, total_messages, channels, json_data)
    
    with open(config.HTML_OUTPUT, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    print(f"   ✨ Generated dynamic HTML with {len(hits)} messages and pagination")
    print(f"   📊 JSON data saved for fast loading")

def _generate_dynamic_html_template(emoji_display: str, total_messages: int, channels: List[str], json_data: dict) -> str:
    """Generate the dynamic HTML template with pagination."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Messages Discord Potentiellement Drôles</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f5f5f5;
            color: #333;
            line-height: 1.4;
        }}
        
        .container {{ max-width: 1400px; margin: 0 auto; padding: 20px; }}
        
        .header {{
            background: white;
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
            text-align: center;
        }}
        
        .header h1 {{
            font-size: 24px;
            margin-bottom: 8px;
            color: #2c3e50;
        }}
        
        .header p {{ color: #666; font-size: 14px; }}
        
        .toolbar {{
            background: white;
            border-radius: 8px;
            padding: 16px;
            margin-bottom: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}
        
        .filters {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
            margin-bottom: 16px;
        }}
        
        .filter-item {{
            display: flex;
            flex-direction: column;
            gap: 4px;
        }}
        
        .filter-item label {{
            font-weight: 600;
            font-size: 12px;
            color: #555;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        
        .filter-item input, .filter-item select {{
            padding: 8px 12px;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 14px;
            background: white;
        }}
        
        .filter-item input:focus, .filter-item select:focus {{
            outline: none;
            border-color: #4a90e2;
        }}
        
        .pagination {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding-top: 16px;
            border-top: 1px solid #eee;
        }}
        
        .pagination-info {{ font-size: 14px; color: #666; }}
        
        .pagination-controls {{
            display: flex;
            gap: 8px;
            align-items: center;
        }}
        
        .pagination-controls button {{
            padding: 6px 12px;
            border: 1px solid #ddd;
            background: white;
            border-radius: 4px;
            cursor: pointer;
            font-size: 12px;
        }}
        
        .pagination-controls button:hover:not(:disabled) {{
            background: #f0f0f0;
        }}
        
        .pagination-controls button:disabled {{
            opacity: 0.5;
            cursor: not-allowed;
        }}
        
        .messages-container {{
            background: white;
            border-radius: 8px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}
        
        .message {{
            padding: 20px;
            border-bottom: 1px solid #f0f0f0;
        }}
        
        .message:last-child {{ border-bottom: none; }}
        
        .message-header {{
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            margin-bottom: 12px;
            gap: 16px;
        }}
        
        .message-info {{
            display: flex;
            align-items: center;
            gap: 12px;
            flex-wrap: wrap;
        }}
        
        .channel-tag {{
            background: #4a90e2;
            color: white;
            padding: 4px 8px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 600;
        }}
        
        .message-date {{
            color: #888;
            font-size: 12px;
        }}
        
        .reaction-badge {{
            background: #f8f9fa;
            border: 1px solid #e9ecef;
            padding: 2px 6px;
            border-radius: 10px;
            font-size: 11px;
            display: flex;
            align-items: center;
            gap: 2px;
        }}
        
        .jump-link {{
            background: #28a745;
            color: white;
            padding: 6px 12px;
            border-radius: 4px;
            text-decoration: none;
            font-size: 12px;
            font-weight: 600;
        }}
        
        .jump-link:hover {{
            background: #218838;
        }}
        
        .message-content {{
            background: #f8f9fa;
            padding: 12px;
            border-radius: 4px;
            margin-bottom: 16px;
            border-left: 3px solid #4a90e2;
            font-style: italic;
            white-space: pre-wrap;
        }}
        
        .media-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
            gap: 12px;
            margin-bottom: 12px;
        }}
        
        .media-item {{
            position: relative;
            background: #f8f9fa;
            border-radius: 4px;
            overflow: hidden;
        }}
        
        .media-item img {{
            width: 100%;
            height: 200px;
            object-fit: cover;
            cursor: pointer;
            transition: opacity 0.2s;
        }}
        
        .media-item img:hover {{
            opacity: 0.9;
        }}
        
        .media-item video {{
            width: 100%;
            height: 200px;
            object-fit: cover;
        }}
        
        .media-badge {{
            position: absolute;
            top: 8px;
            right: 8px;
            background: rgba(0,0,0,0.7);
            color: white;
            padding: 2px 6px;
            border-radius: 2px;
            font-size: 10px;
        }}
        
        .message-id {{
            color: #999;
            font-size: 10px;
            font-family: 'Courier New', monospace;
        }}
        
        .loading, .no-results {{
            text-align: center;
            padding: 40px;
            color: #666;
        }}
        
        .modal {{
            display: none;
            position: fixed;
            z-index: 1000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.9);
        }}
        
        .modal-content {{
            margin: auto;
            display: block;
            max-width: 90%;
            max-height: 90%;
            object-fit: contain;
        }}
        
        .close {{
            position: absolute;
            top: 20px;
            right: 30px;
            color: white;
            font-size: 30px;
            cursor: pointer;
        }}
        
        @media (max-width: 768px) {{
            .container {{ padding: 10px; }}
            .filters {{ grid-template-columns: 1fr; }}
            .message-header {{ flex-direction: column; align-items: flex-start; }}
            .media-grid {{ grid-template-columns: 1fr; }}
            .pagination {{ flex-direction: column; gap: 12px; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>Messages Discord Potentiellement Drôles</h1>
            <p>{total_messages} messages au total trouvés</p>
        </div>
        
        <div class="toolbar">
            <div class="filters">
                <div class="filter-item">
                    <label>Recherche</label>
                    <input type="text" id="search" placeholder="Rechercher contenu, salon, ou date...">
                </div>
                
                <div class="filter-item">
                    <label>Salon</label>
                    <select id="channel-filter">
                        <option value="">Tous les salons</option>
                        {''.join(f'<option value="{channel}">{channel}</option>' for channel in channels)}
                    </select>
                </div>
                
                <div class="filter-item">
                    <label>Trier par</label>
                    <select id="sort-order">
                        <option value="newest">Plus récent d'abord</option>
                        <option value="oldest">Plus ancien d'abord</option>
                        <option value="channel">Par salon</option>
                        <option value="reactions">Par nombre de réactions</option>
                    </select>
                </div>
                
                <div class="filter-item">
                    <label>Filtre média</label>
                    <select id="media-filter">
                        <option value="">Tous les messages</option>
                        <option value="with-media">Avec médias seulement</option>
                        <option value="text-only">Texte seulement</option>
                    </select>
                </div>
                
                <div class="filter-item">
                    <label>Par page</label>
                    <select id="page-size">
                        <option value="25">25</option>
                        <option value="50" selected>50</option>
                        <option value="100">100</option>
                        <option value="200">200</option>
                    </select>
                </div>
            </div>
            
            <div class="pagination">
                <div id="results-info">Chargement...</div>
                <div class="pagination-controls">
                    <button id="first-page" disabled>Premier</button>
                    <button id="prev-page" disabled>Précédent</button>
                    <span id="page-info">Page 1 sur 1</span>
                    <button id="next-page" disabled>Suivant</button>
                    <button id="last-page" disabled>Dernier</button>
                </div>
            </div>
        </div>
        
        <div class="messages-container">
            <div id="loading" class="loading">Chargement des messages...</div>
            <div id="messages-list" style="display: none;"></div>
            <div id="no-results" class="no-results" style="display: none;">
                <p>Aucun message trouvé correspondant à vos filtres</p>
            </div>
        </div>
    </div>
    
    <div id="imageModal" class="modal">
        <span class="close" onclick="closeModal()">&times;</span>
        <img class="modal-content" id="modalImage">
    </div>
    
    <script>
        // Embedded data for offline use
        const DATA = {json.dumps(json_data, ensure_ascii=False)};
        
        // Global state
        let allMessages = [];
        let filteredMessages = [];
        let currentPage = 1;
        let pageSize = 50;
        
        // DOM elements
        const searchInput = document.getElementById('search');
        const channelFilter = document.getElementById('channel-filter');
        const sortOrder = document.getElementById('sort-order');
        const mediaFilter = document.getElementById('media-filter');
        const pageSizeSelect = document.getElementById('page-size');
        const messagesList = document.getElementById('messages-list');
        const noResults = document.getElementById('no-results');
        const loading = document.getElementById('loading');
        const resultsInfo = document.getElementById('results-info');
        const pageInfo = document.getElementById('page-info');
        
        // Pagination buttons
        const firstPageBtn = document.getElementById('first-page');
        const prevPageBtn = document.getElementById('prev-page');
        const nextPageBtn = document.getElementById('next-page');
        const lastPageBtn = document.getElementById('last-page');
        
        // Load data and initialize
        function loadData() {{
            try {{
                // Use embedded data instead of fetching
                allMessages = DATA.messages;
                filteredMessages = [...allMessages];
                
                // Debug: Log media URLs to console
                console.log('Total messages loaded:', allMessages.length);
                let videoCount = 0;
                allMessages.forEach((msg, index) => {{
                    if (msg.media_urls && msg.media_urls.length > 0) {{
                        console.log(`Message ${{index + 1}} media:`, msg.media_urls);
                        msg.media_urls.forEach(url => {{
                            const videoExtensions = /\\.(mp4|mov|webm|avi|mkv|flv|m4v|3gp|wmv)$/i;
                            const discordVideo = url.includes('cdn.discordapp.com') && (url.includes('.mp4') || url.includes('.mov') || url.includes('.webm'));
                            if (videoExtensions.test(url) || discordVideo) {{
                                videoCount++;
                                console.log('Video detected:', url);
                            }}
                        }});
                    }}
                }});
                console.log('Total videos detected:', videoCount);
                
                // Initialize filters
                initializeFilters();
                
                // Hide loading, show content
                loading.style.display = 'none';
                messagesList.style.display = 'block';
                
                // Initial render
                filterAndSort();
            }} catch (error) {{
                console.error('Error loading data:', error);
                loading.innerHTML = '❌ Erreur lors du chargement des données de messages';
            }}
        }}
        
        function initializeFilters() {{
            searchInput.addEventListener('input', debounce(filterAndSort, 300));
            channelFilter.addEventListener('change', filterAndSort);
            sortOrder.addEventListener('change', filterAndSort);
            mediaFilter.addEventListener('change', filterAndSort);
            pageSizeSelect.addEventListener('change', () => {{
                pageSize = parseInt(pageSizeSelect.value);
                currentPage = 1;
                updateDisplay();
            }});
            
            // Pagination controls
            firstPageBtn.addEventListener('click', () => {{ currentPage = 1; updateDisplay(); }});
            prevPageBtn.addEventListener('click', () => {{ if (currentPage > 1) {{ currentPage--; updateDisplay(); }} }});
            nextPageBtn.addEventListener('click', () => {{ if (currentPage < getTotalPages()) {{ currentPage++; updateDisplay(); }} }});
            lastPageBtn.addEventListener('click', () => {{ currentPage = getTotalPages(); updateDisplay(); }});
        }}
        
        function debounce(func, wait) {{
            let timeout;
            return function executedFunction(...args) {{
                const later = () => {{
                    clearTimeout(timeout);
                    func(...args);
                }};
                clearTimeout(timeout);
                timeout = setTimeout(later, wait);
            }};
        }}
        
        function filterAndSort() {{
            const searchTerm = searchInput.value.toLowerCase();
            const selectedChannel = channelFilter.value;
            const sortBy = sortOrder.value;
            const mediaFilterValue = mediaFilter.value;
            
            // Filter messages
            filteredMessages = allMessages.filter(msg => {{
                const channelMatch = !selectedChannel || msg.channel === selectedChannel;
                const searchMatch = !searchTerm || 
                    msg.channel.toLowerCase().includes(searchTerm) ||
                    msg.readable_date.toLowerCase().includes(searchTerm) ||
                    msg.content.toLowerCase().includes(searchTerm);
                
                const mediaMatch = mediaFilterValue === '' || 
                    (mediaFilterValue === 'with-media' && msg.media_urls.length > 0) ||
                    (mediaFilterValue === 'text-only' && msg.media_urls.length === 0);
                
                return channelMatch && searchMatch && mediaMatch;
            }});
            
            // Sort messages
            filteredMessages.sort((a, b) => {{
                if (sortBy === 'newest') return new Date(b.timestamp) - new Date(a.timestamp);
                if (sortBy === 'oldest') return new Date(a.timestamp) - new Date(b.timestamp);
                if (sortBy === 'channel') return a.channel.localeCompare(b.channel);
                if (sortBy === 'reactions') return b.reaction_count - a.reaction_count;
                return 0;
            }});
            
            // Reset to first page
            currentPage = 1;
            updateDisplay();
        }}
        
        function updateDisplay() {{
            const totalPages = getTotalPages();
            const startIndex = (currentPage - 1) * pageSize;
            const endIndex = Math.min(startIndex + pageSize, filteredMessages.length);
            const pageMessages = filteredMessages.slice(startIndex, endIndex);
            
            // Update pagination info
            resultsInfo.textContent = `Affichage ${{startIndex + 1}}-${{endIndex}} sur ${{filteredMessages.length}} messages`;
            pageInfo.textContent = `Page ${{currentPage}} sur ${{totalPages}}`;
            
            // Update pagination buttons
            firstPageBtn.disabled = currentPage === 1;
            prevPageBtn.disabled = currentPage === 1;
            nextPageBtn.disabled = currentPage === totalPages;
            lastPageBtn.disabled = currentPage === totalPages;
            
            // Render messages
            if (pageMessages.length === 0) {{
                messagesList.style.display = 'none';
                noResults.style.display = 'block';
            }} else {{
                messagesList.style.display = 'block';
                noResults.style.display = 'none';
                messagesList.innerHTML = pageMessages.map(generateMessageHTML).join('');
            }}
        }}
        
        function getTotalPages() {{
            return Math.max(1, Math.ceil(filteredMessages.length / pageSize));
        }}
        
        function generateMessageHTML(msg) {{
            const contentHtml = msg.content && msg.content.trim() ? 
                `<div class="message-content">"${{msg.content}}"</div>` : '';
            
            const mediaHtml = msg.media_urls.length > 0 ? 
                `<div class="media-grid">${{msg.media_urls.map(generateMediaHTML).join('')}}</div>` : '';
            
            return `
                <div class="message">
                    <div class="message-header">
                        <div class="message-info">
                            <div class="channel-tag">#${{msg.channel}}</div>
                            <div class="message-date">${{msg.readable_date}}</div>
                            <div class="reaction-badge">
                                <span>${{msg.emoji_used}}</span>
                                <span>${{msg.reaction_count}}</span>
                            </div>
                        </div>
                        <a href="${{msg.jump_url}}" target="_blank" class="jump-link">Ouvrir le message</a>
                    </div>
                    ${{contentHtml}}
                    ${{mediaHtml}}
                    <div class="message-id">ID: ${{msg.message_id}}</div>
                </div>
            `;
        }}
        
        function generateMediaHTML(url) {{
            // Comprehensive video detection
            const videoExtensions = /\\.(mp4|mov|webm|avi|mkv|flv|m4v|3gp|wmv|ogv)$/i;
            const hasVideoExtension = videoExtensions.test(url);
            const isDiscordAttachment = url.includes('cdn.discordapp.com/attachments/');
            
            // Check if Discord attachment might be a video even without clear extension
            const potentialVideo = isDiscordAttachment && (
                url.includes('.mp4') || 
                url.includes('.mov') || 
                url.includes('.webm') ||
                url.includes('.avi') ||
                url.includes('video')
            );
            
            const isVideo = hasVideoExtension || potentialVideo;
            const badge = isVideo ? 'VIDÉO' : 'IMAGE';
            
            console.log('Analyzing media:', {{
                url: url,
                hasVideoExtension: hasVideoExtension,
                isDiscordAttachment: isDiscordAttachment,
                potentialVideo: potentialVideo,
                finalDecision: isVideo
            }});
            
            if (isVideo) {{
                return `
                    <div class="media-item">
                        <video controls preload="metadata" style="width: 100%; height: 200px; object-fit: cover;"
                               onloadstart="console.log('Video loading started:', this.src)"
                               onloadeddata="console.log('Video data loaded:', this.src)"
                               onerror="console.error('Video failed to load:', this.src); this.style.display='none'; this.nextElementSibling.style.display='block';">
                            <source src="${{url}}" type="video/mp4">
                            <source src="${{url}}" type="video/webm">
                            <source src="${{url}}" type="video/quicktime">
                            <source src="${{url}}" type="video/x-msvideo">
                            Votre navigateur ne supporte pas la balise vidéo.
                        </video>
                        <div style="display: none; padding: 10px; text-align: center; background: #f0f0f0;">
                            <p>⚠️ Erreur de chargement de la vidéo</p>
                            <a href="${{url}}" target="_blank" style="color: #4a90e2;">Ouvrir dans un nouvel onglet</a>
                        </div>
                        <div class="media-badge">${{badge}}</div>
                    </div>
                `;
            }} else {{
                return `
                    <div class="media-item">
                        <img src="${{url}}" alt="Media" onclick="openModal(this.src)" 
                             onload="console.log('Image loaded:', this.src)"
                             onerror="console.error('Image failed to load:', this.src); this.parentElement.style.display='none'"
                             style="width: 100%; height: 200px; object-fit: cover; cursor: pointer;">
                        <div class="media-badge">${{badge}}</div>
                    </div>
                `;
            }}
        }}
        
        // Modal functions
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
        
        // Initialize when page loads
        window.addEventListener('DOMContentLoaded', loadData);
    </script>
</body>
</html>"""
