#!/usr/bin/env python3
"""
Discord Reaction Scanner
========================

A simple tool to scan Discord servers for messages with specific emoji reactions.
Finds ALL messages that have the target reactions, not just ones from specific users.

Quick Setup:
1. Create a .env file with your Discord bot token and emojis
2. Run: python main.py

For detailed setup instructions, see README.md
"""

from core.bot import ReactionBot

if __name__ == "__main__":
    bot = ReactionBot()
    bot.run()
