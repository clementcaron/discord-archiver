#!/usr/bin/env python3
"""
Text sanitizers for Discord Archiver
Cleans and normalizes Discord message content for RAG ingestion
"""

import re
from typing import Optional, Dict, List
import logging

logger = logging.getLogger(__name__)


class TextSanitizer:
    """Sanitizes Discord message text for RAG processing"""
    
    # Discord mention patterns
    USER_MENTION_PATTERN = re.compile(r'<@!?(\d+)>')
    ROLE_MENTION_PATTERN = re.compile(r'<@&(\d+)>')
    CHANNEL_MENTION_PATTERN = re.compile(r'<#(\d+)>')
    
    # Discord custom emoji pattern
    CUSTOM_EMOJI_PATTERN = re.compile(r'<a?:(\w+):(\d+)>')
    
    # URL pattern
    URL_PATTERN = re.compile(r'https?://[^\s]+')
    
    # Discord markdown patterns
    SPOILER_PATTERN = re.compile(r'\|\|(.*?)\|\|')
    CODE_BLOCK_PATTERN = re.compile(r'```.*?```', re.DOTALL)
    INLINE_CODE_PATTERN = re.compile(r'`([^`]+)`')
    
    @staticmethod
    def clean_content(text: str, 
                     remove_mentions: bool = False,
                     remove_custom_emoji: bool = True,
                     normalize_whitespace: bool = True,
                     preserve_urls: bool = True,
                     preserve_markdown: bool = False) -> str:
        """
        Clean and normalize message content
        
        Args:
            text: Raw message content
            remove_mentions: Remove user/role/channel mentions
            remove_custom_emoji: Remove Discord custom emoji
            normalize_whitespace: Collapse multiple spaces/newlines
            preserve_urls: Keep URLs intact
            preserve_markdown: Keep Discord markdown formatting
            
        Returns:
            Cleaned text
        """
        if not text:
            return ""
        
        cleaned = text
        
        # 1. Handle mentions
        if remove_mentions:
            # Replace mentions with placeholder
            cleaned = TextSanitizer.USER_MENTION_PATTERN.sub('[USER]', cleaned)
            cleaned = TextSanitizer.ROLE_MENTION_PATTERN.sub('[ROLE]', cleaned)
            cleaned = TextSanitizer.CHANNEL_MENTION_PATTERN.sub('[CHANNEL]', cleaned)
        else:
            # Keep mention structure but make it readable
            cleaned = TextSanitizer.USER_MENTION_PATTERN.sub(r'@user_\1', cleaned)
            cleaned = TextSanitizer.ROLE_MENTION_PATTERN.sub(r'@role_\1', cleaned)
            cleaned = TextSanitizer.CHANNEL_MENTION_PATTERN.sub(r'#channel_\1', cleaned)
        
        # 2. Handle custom emoji
        if remove_custom_emoji:
            # Replace with emoji name
            cleaned = TextSanitizer.CUSTOM_EMOJI_PATTERN.sub(r':\1:', cleaned)
        
        # 3. Handle markdown (if not preserving)
        if not preserve_markdown:
            # Remove spoiler tags but keep content
            cleaned = TextSanitizer.SPOILER_PATTERN.sub(r'\1', cleaned)
            
            # Remove code block markers but keep content
            cleaned = re.sub(r'```(?:\w+)?\n?', '', cleaned)
            
            # Remove inline code markers
            cleaned = TextSanitizer.INLINE_CODE_PATTERN.sub(r'\1', cleaned)
            
            # Remove bold/italic/strikethrough markers
            cleaned = re.sub(r'\*\*\*(.+?)\*\*\*', r'\1', cleaned)  # Bold+italic
            cleaned = re.sub(r'\*\*(.+?)\*\*', r'\1', cleaned)      # Bold
            cleaned = re.sub(r'\*(.+?)\*', r'\1', cleaned)          # Italic
            cleaned = re.sub(r'__(.+?)__', r'\1', cleaned)          # Underline
            cleaned = re.sub(r'~~(.+?)~~', r'\1', cleaned)          # Strikethrough
            cleaned = re.sub(r'_(.+?)_', r'\1', cleaned)            # Italic (underscore)
        
        # 4. Normalize whitespace
        if normalize_whitespace:
            # Replace multiple spaces with single space
            cleaned = re.sub(r' +', ' ', cleaned)
            
            # Replace multiple newlines with double newline (paragraph separator)
            cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
            
            # Remove leading/trailing whitespace
            cleaned = cleaned.strip()
        
        return cleaned
    
    @staticmethod
    def extract_urls(text: str) -> List[str]:
        """Extract all URLs from text"""
        if not text:
            return []
        return TextSanitizer.URL_PATTERN.findall(text)
    
    @staticmethod
    def has_links(text: str) -> bool:
        """Check if text contains any URLs"""
        if not text:
            return False
        return bool(TextSanitizer.URL_PATTERN.search(text))
    
    @staticmethod
    def extract_mentions(text: str) -> Dict[str, List[str]]:
        """
        Extract all mentions from text
        
        Returns:
            Dict with 'users', 'roles', 'channels' lists of IDs
        """
        if not text:
            return {'users': [], 'roles': [], 'channels': []}
        
        return {
            'users': TextSanitizer.USER_MENTION_PATTERN.findall(text),
            'roles': TextSanitizer.ROLE_MENTION_PATTERN.findall(text),
            'channels': TextSanitizer.CHANNEL_MENTION_PATTERN.findall(text)
        }
    
    @staticmethod
    def is_spam(text: str, max_repetition: int = 10) -> bool:
        """
        Detect potential spam content
        
        Args:
            text: Message content
            max_repetition: Maximum allowed character/word repetition
            
        Returns:
            True if likely spam
        """
        if not text:
            return False
        
        # Check for excessive character repetition
        if re.search(r'(.)\1{' + str(max_repetition) + r',}', text):
            return True
        
        # Check for excessive word repetition
        words = text.lower().split()
        if len(words) > 5:
            word_counts = {}
            for word in words:
                word_counts[word] = word_counts.get(word, 0) + 1
                if word_counts[word] > max_repetition:
                    return True
        
        return False
    
    @staticmethod
    def truncate(text: str, max_length: int = 1000, suffix: str = "...") -> str:
        """
        Truncate text to maximum length
        
        Args:
            text: Text to truncate
            max_length: Maximum length
            suffix: Suffix to add if truncated
            
        Returns:
            Truncated text
        """
        if not text or len(text) <= max_length:
            return text
        
        return text[:max_length - len(suffix)] + suffix
    
    @staticmethod
    def get_content_metadata(text: str) -> Dict[str, any]:
        """
        Extract metadata about message content
        
        Returns:
            Dict with length, has_urls, has_mentions, etc.
        """
        if not text:
            return {
                'length': 0,
                'has_urls': False,
                'has_mentions': False,
                'has_custom_emoji': False,
                'url_count': 0,
                'mention_count': 0
            }
        
        mentions = TextSanitizer.extract_mentions(text)
        total_mentions = len(mentions['users']) + len(mentions['roles']) + len(mentions['channels'])
        urls = TextSanitizer.extract_urls(text)
        
        return {
            'length': len(text),
            'has_urls': len(urls) > 0,
            'has_mentions': total_mentions > 0,
            'has_custom_emoji': bool(TextSanitizer.CUSTOM_EMOJI_PATTERN.search(text)),
            'url_count': len(urls),
            'mention_count': total_mentions,
            'urls': urls,
            'mentions': mentions
        }
