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

async def check_user_reacted(reaction: discord.Reaction, target_user_id: int) -> bool:
    """Check if target user reacted with this emoji."""
    try:
        async for user in reaction.users(limit=None):
            if user.id == target_user_id:
                return True
        return False
    except (discord.Forbidden, discord.HTTPException):
        return False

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
        if any(attachment.filename.lower().endswith(ext) for ext in ['.png', '.jpg', '.jpeg', '.gif', '.webp', '.mp4', '.mov', '.webm']):
            media_urls.append(attachment.url)
    
    # Embeds
    for embed in msg.embeds:
        if embed.image and embed.image.url:
            media_urls.append(embed.image.url)
        if embed.video and embed.video.url:
            media_urls.append(embed.video.url)
        if embed.thumbnail and embed.thumbnail.url:
            media_urls.append(embed.thumbnail.url)
    
    # Simplified timestamp
    simplified_timestamp = msg.created_at.replace(second=0, microsecond=0).isoformat()
    
    return (msg.jump_url, simplified_timestamp, channel_name, content, media_urls, target_emoji, reaction_count)

async def process_message_batch(messages: List[discord.Message], target_emojis: List[str], 
                               target_user_id: int, channel_name: str, progress_bar: tqdm) -> List[Tuple]:
    """Process a batch of messages and return hits."""
    hits = []
    
    for msg in messages:
        # Skip messages without reactions
        if not msg.reactions:
            progress_bar.update(1)
            continue
        
        # Check each target emoji
        for target_emoji in target_emojis:
            target_reaction = None
            
            # Find matching reaction
            for reaction in msg.reactions:
                if str(reaction.emoji) == target_emoji:
                    target_reaction = reaction
                    break
            
            if target_reaction and await check_user_reacted(target_reaction, target_user_id):
                hit = extract_message_data(msg, target_emoji, target_reaction.count, channel_name)
                hits.append(hit)
                progress_bar.set_postfix({"Found": f"+{len(hits)}"})
                break  # Avoid double-counting
        
        progress_bar.update(1)
    
    return hits
