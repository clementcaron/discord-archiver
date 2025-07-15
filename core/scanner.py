"""Discord channel scanner."""

import asyncio
import discord
from tqdm import tqdm
from typing import Set, List, Tuple

import config
from utils.message_processor import process_message_batch
from utils.progress import save_progress

async def scan_channel(channel: discord.TextChannel, semaphore: asyncio.Semaphore, 
                      processed_channels: Set[int], all_hits: List[Tuple]) -> None:
    """Scan a single channel for reacted messages."""
    async with semaphore:
        # Skip if already processed
        if channel.id in processed_channels:
            print(f"⏭️  {channel.guild.name}/#{channel.name}: already processed (skipped)")
            return
        
        # Check if channel has messages in timeframe
        if not await _channel_has_messages(channel):
            print(f"📭 {channel.guild.name}/#{channel.name}: no messages in timeframe")
            processed_channels.add(channel.id)
            return
        
        # Scan channel
        await _process_channel_messages(channel, processed_channels, all_hits)

async def _channel_has_messages(channel: discord.TextChannel) -> bool:
    """Quick check if channel has any messages in timeframe."""
    try:
        async for _ in channel.history(limit=1, oldest_first=True, after=config.CUTOFF):
            return True
        return False
    except (discord.Forbidden, discord.HTTPException):
        print(f"🚫 {channel.guild.name}/#{channel.name}: no permission (skipped)")
        return False

async def _process_channel_messages(channel: discord.TextChannel, processed_channels: Set[int], 
                                   all_hits: List[Tuple]) -> None:
    """Process all messages in a channel."""
    scanned = found = 0
    batch = []
    batch_count = 0
    
    print(f"🔍 Starting scan: {channel.guild.name}/#{channel.name}")
    print(f"    ⚙️  Using batch size: {config.BATCH_SIZE}")
    
    try:
        # Process ALL messages in batches to show proper progress
        async for msg in channel.history(limit=None, oldest_first=True, after=config.CUTOFF):
            batch.append(msg)
            scanned += 1
            
            # Process batch when full
            if len(batch) >= config.BATCH_SIZE:
                batch_count += 1
                print(f"    📦 Processing batch {batch_count}: {len(batch)} messages (target: {config.BATCH_SIZE})")
                batch_hits = await _process_batch(batch, batch_count, scanned, channel.name)
                found += len(batch_hits)
                all_hits.extend(batch_hits)
                batch.clear()
                
                # Rate limiting and progress saving
                await asyncio.sleep(config.RATE_LIMIT_DELAY)
                if batch_count % 10 == 0:
                    save_progress(all_hits, processed_channels)
                    print(f"    💾 Progress checkpoint: {scanned:,} scanned, {found} found so far")
        
        # Process remaining messages
        if batch:
            batch_count += 1
            print(f"    📦 Processing final batch {batch_count}: {len(batch)} messages (remaining)")
            batch_hits = await _process_batch(batch, batch_count, scanned, channel.name, is_final=True)
            found += len(batch_hits)
            all_hits.extend(batch_hits)
        
        processed_channels.add(channel.id)
        print(f"🎉 {channel.guild.name}/#{channel.name}: COMPLETE!")
        print(f"    📊 Scanned: {scanned:,} messages | Found: {found} matches")
        print()
        
    except discord.Forbidden:
        print(f"🚫 {channel.guild.name}/#{channel.name}: no permission (skipped)")
    except discord.HTTPException as e:
        print(f"⚠️  {channel.guild.name}/#{channel.name}: HTTP error {e}")
        processed_channels.discard(channel.id)

async def _process_batch(batch: List[discord.Message], batch_count: int, total_scanned: int, 
                        channel_name: str, is_final: bool = False) -> List[Tuple]:
    """Process a single batch of messages."""
    batch_type = "Final batch" if is_final else f"Batch {batch_count}"
    start_msg = total_scanned - len(batch) + 1
    
    with tqdm(
        total=len(batch),
        unit="msg",
        desc=f"  📨 {batch_type} ({start_msg:,}-{total_scanned:,})",
        leave=False,
        ncols=90,
        bar_format='{desc}: {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt} {unit} {postfix}'
    ) as progress_bar:
        hits = await process_message_batch(batch, config.EMOJIS, None, channel_name, progress_bar)
    
    if hits:
        print(f"    ✅ {batch_type}: {len(batch):,} messages → {len(hits)} matches found!")
    else:
        print(f"    ⏭️  {batch_type}: {len(batch):,} messages → no matches")
    return hits
