"""Main Discord bot client."""

import asyncio
import discord
from typing import List, Tuple, Set

import config
from core.scanner import scan_channel
from utils.progress import load_progress, save_progress, cleanup_progress
from utils.export import export_to_csv, generate_html
from utils.message_processor import channel_is_target

class ReactionBot:
    """Discord bot for scanning reactions."""
    
    def __init__(self):
        intents = discord.Intents.none()
        intents.message_content = True
        intents.guild_messages = True
        intents.guild_reactions = True
        intents.guilds = True
        
        self.client = discord.Client(intents=intents)
        self.client.event(self.on_ready)
        
        self.hits: List[Tuple] = []
        self.processed_channels: Set[int] = set()
    
    async def on_ready(self):
        """Handle bot ready event."""
        # Reload configuration to get latest .env values
        config.reload_config()
        
        print(f"Logged in as {self.client.user} (id={self.client.user.id})")
        print(f"🎯 Searching for messages with reactions: {', '.join(config.EMOJIS)}")
        print(f"📊 Will find ALL messages with these reactions (not user-specific)")
        if config.CUTOFF:
            print(f"📅 Only scanning messages after: {config.CUTOFF}")
        print()
        
        # Load previous progress
        self.hits, self.processed_channels, resumed = load_progress()
        if resumed:
            print()
        
        # Scan channels
        await self._scan_all_channels()
        
        # Export results
        await self._export_results()
        
        # Cleanup and close
        cleanup_progress()
        await self.client.close()
    
    async def _scan_all_channels(self):
        """Scan all target channels concurrently."""
        semaphore = asyncio.Semaphore(config.MAX_CONCURRENT_CHANNELS)
        tasks = []
        total_channels = 0
        
        for guild in self.client.guilds:
            targets = [ch for ch in guild.text_channels if channel_is_target(ch, config.FILTER_CHANNEL_ID_INT)]
            if not targets:
                continue
            
            print(f"=== {guild.name} ===")
            
            for channel in targets:
                if channel.id not in self.processed_channels:
                    task = asyncio.create_task(scan_channel(channel, semaphore, self.processed_channels, self.hits))
                    tasks.append(task)
                    total_channels += 1
        
        if tasks:
            print(f"🚀 Processing {total_channels} channels with up to {config.MAX_CONCURRENT_CHANNELS} concurrent...")
            print(f"⚙️  Settings: batch_size={config.BATCH_SIZE}, rate_limit_delay={config.RATE_LIMIT_DELAY}s")
            print()
            
            await asyncio.gather(*tasks, return_exceptions=True)
            save_progress(self.hits, self.processed_channels)
        else:
            print("✅ All channels already processed!")
    
    async def _export_results(self):
        """Export results to CSV and HTML."""
        export_to_csv(self.hits)
        generate_html(self.hits)
        
        print(f"\n🎉 Finished – {len(self.hits)} total matches written to:")
        print(f"   📄 CSV: my_reacted_messages.csv")
        print(f"   🌐 Interactive HTML: my_reacted_messages.html")
        print(f"   💡 Open my_reacted_messages.html in your browser to view messages interactively!")
        print(f"   🔍 Found messages with {', '.join(config.EMOJIS)} reactions from all users")
    
    def run(self):
        """Start the bot."""
        self.client.run(config.TOKEN)
