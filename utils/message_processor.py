"""Message processing utilities."""

import asyncio
import discord
from tqdm import tqdm
from typing import List, Tuple

def channel_is_target(channel: discord.TextChannel, filter_channel_id: int = None) -> bool:
    """Check if channel should be scanned."""
    if filter_channel_id:
        return channel.id == filter_channel_id
    return True

async def check_message_has_target_reactions(msg: discord.Message, target_emojis: List[str]) -> Tuple[str, int]:
    """Check if message has any target reactions and return (emoji, count) or (None, 0)."""
    if not msg.reactions:
        return None, 0
    
    # Check each reaction on the message
    for reaction in msg.reactions:
        emoji_str = str(reaction.emoji)
        if emoji_str in target_emojis:
            return emoji_str, reaction.count
    
    return None, 0

def extract_message_data(msg: discord.Message, target_emoji: str, reaction_count: int, channel_name: str) -> Tuple:
    """Extract all relevant data from a message."""
    # Clean content
    content = msg.content[:200] + "..." if len(msg.content) > 200 else msg.content
    if not content.strip():
        content = ""
    
    # Extract media URLs
    media_urls = []
    
    # Attachments
    for attachment in msg.attachments:
        # Include more video formats and better detection
        video_extensions = ['.mp4', '.mov', '.webm', '.avi', '.mkv', '.flv', '.m4v']
        image_extensions = ['.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.tiff']
        
        if any(attachment.filename.lower().endswith(ext) for ext in video_extensions + image_extensions):
            media_urls.append(attachment.url)
    
    # Embeds - improve video detection
    for embed in msg.embeds:
        if embed.image and embed.image.url:
            media_urls.append(embed.image.url)
        if embed.video and embed.video.url:
            media_urls.append(embed.video.url)
        if embed.thumbnail and embed.thumbnail.url:
            # Only add thumbnails if they're not tiny
            if embed.thumbnail.width and embed.thumbnail.width > 100:
                media_urls.append(embed.thumbnail.url)
    
    # Simplified timestamp
    simplified_timestamp = msg.created_at.replace(second=0, microsecond=0).isoformat()
    
    return (msg.jump_url, simplified_timestamp, channel_name, content, media_urls, target_emoji, reaction_count)

async def process_message_batch(messages: List[discord.Message], target_emojis: List[str], 
                               unused_param, channel_name: str, progress_bar: tqdm) -> List[Tuple]:
    """Process a batch of messages and return hits for messages with target reactions."""
    hits = []
    
    for msg in messages:
        # Quick pre-filter: skip messages without reactions entirely
        if not msg.reactions:
            progress_bar.update(1)
            continue
            
        # Check if message has any target reactions
        emoji_used, reaction_count = await check_message_has_target_reactions(msg, target_emojis)
        
        if emoji_used:  # Message has one of our target reactions
            hit = extract_message_data(msg, emoji_used, reaction_count, channel_name)
            hits.append(hit)
            progress_bar.set_postfix({"Found": f"+{len(hits)}"})
        
        progress_bar.update(1)
    
    return hits
