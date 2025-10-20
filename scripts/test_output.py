#!/usr/bin/env python3
"""
Test the new logging output system
"""

import sys
sys.path.insert(0, '/home/clement/projects/discord-bot')

import config
from tqdm import tqdm
import time

# Test normal mode
print("=" * 70)
print("Testing Normal Mode Output:")
print("=" * 70)
print()

config.VERBOSE_LOGGING = False

print("=" * 70)
print("🤖 Discord Archiver")
print("=" * 70)
print(f"📋 Channels: 1")
print(f"💾 Database: localhost/discord_archive")
print(f"📁 Media: ./archive_data/media")
print("=" * 70)
print()

print(f"🔗 Connected as: TestBot")
print()

print(f"💾 Connecting to database...")
print(f"   Database: 231,234 total messages")
print()

print(f"📂 Channel: #test-channel")
print(f"   Existing: 100 messages")
print(f"   Resume: From message 1234567890")

# Simulate progress bar
pbar = tqdm(
    total=50,
    desc=f"📥 {'#test-channel'[:30]:30}",
    unit="msg",
    bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]",
    leave=True
)

for i in range(50):
    pbar.update(1)
    time.sleep(0.01)

pbar.close()

print()
print("─" * 70)
print(f"✅ Archived 50 new messages")
print(f"📊 Total in database: 150 messages")
print("─" * 70)

print()
print("=" * 70)
print("🎉 Archiving Complete!")
print("=" * 70)
print(f"📊 Total Messages: 150")
print(f"📎 Total Attachments: 25")
print(f"💾 Database Size: 2.5 MB")
print("=" * 70)
