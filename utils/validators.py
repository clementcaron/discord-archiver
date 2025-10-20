#!/usr/bin/env python3
"""
Data validators for Discord Archiver
Ensures message and attachment data quality for RAG ingestion
"""

from typing import Tuple, List, Dict, Any
from datetime import datetime
import re
import logging

logger = logging.getLogger(__name__)


class MessageValidator:
    """Validates message data for RAG-ready quality"""
    
    # Maximum content length (prevent spam/abuse)
    MAX_CONTENT_LENGTH = 10000
    
    # Minimum content length (avoid empty noise)
    MIN_CONTENT_LENGTH = 0  # Allow empty (could have attachments)
    
    @staticmethod
    def validate(message_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate a message for data quality
        
        Args:
            message_data: Dictionary with message fields
            
        Returns:
            (is_valid, errors) tuple
        """
        errors = []
        
        # 1. Required fields validation
        required_fields = {
            'id': int,
            'channel_id': int,
            'author_id': int,
            'author_name': str,
            'timestamp': (str, datetime)
        }
        
        for field, expected_type in required_fields.items():
            value = message_data.get(field)
            
            if value is None:
                errors.append(f"missing_{field}")
                continue
            
            if not isinstance(value, expected_type):
                errors.append(f"invalid_{field}_type")
        
        # 2. Content validation (if present)
        content = message_data.get('content')
        if content:
            # Check for valid unicode
            try:
                content.encode('utf-8').decode('utf-8')
            except (UnicodeError, AttributeError):
                errors.append("invalid_unicode")
            
            # Check content length
            content_len = len(content)
            if content_len > MessageValidator.MAX_CONTENT_LENGTH:
                errors.append("content_too_long")
                logger.warning(f"Message {message_data.get('id')} content too long: {content_len} chars")
        
        # 3. ID validation (must be positive integers)
        for id_field in ['id', 'channel_id', 'author_id', 'guild_id', 'thread_id', 'reference_message_id']:
            value = message_data.get(id_field)
            if value is not None:
                try:
                    if int(value) <= 0:
                        errors.append(f"invalid_{id_field}_value")
                except (ValueError, TypeError):
                    errors.append(f"invalid_{id_field}_format")
        
        # 4. Timestamp validation
        timestamp = message_data.get('timestamp')
        if timestamp:
            if isinstance(timestamp, str):
                try:
                    # Try parsing ISO format
                    datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                except (ValueError, AttributeError):
                    errors.append("invalid_timestamp_format")
            elif not isinstance(timestamp, datetime):
                errors.append("invalid_timestamp_type")
        
        # 5. Boolean field validation
        for bool_field in ['is_pinned', 'is_thread_starter', 'has_media', 'has_links']:
            value = message_data.get(bool_field)
            if value is not None and not isinstance(value, bool):
                # Try to convert
                if value in (0, 1, '0', '1', 'true', 'false', 'True', 'False'):
                    continue  # Acceptable
                else:
                    errors.append(f"invalid_{bool_field}_type")
        
        # 6. Reaction count validation
        reaction_count = message_data.get('reaction_count')
        if reaction_count is not None:
            try:
                if int(reaction_count) < 0:
                    errors.append("invalid_reaction_count")
            except (ValueError, TypeError):
                errors.append("invalid_reaction_count_type")
        
        is_valid = len(errors) == 0
        
        if not is_valid:
            logger.debug(f"Message {message_data.get('id')} validation failed: {errors}")
        
        return is_valid, errors
    
    @staticmethod
    def validate_batch(messages: List[Dict[str, Any]]) -> List[Tuple[bool, List[str]]]:
        """
        Validate multiple messages
        
        Returns:
            List of (is_valid, errors) tuples
        """
        return [MessageValidator.validate(msg) for msg in messages]


class AttachmentValidator:
    """Validates attachment data"""
    
    # Maximum file size (100MB)
    MAX_FILE_SIZE = 100 * 1024 * 1024
    
    # Valid Discord CDN domains
    VALID_CDN_DOMAINS = [
        'cdn.discordapp.com',
        'media.discordapp.net',
        'images-ext-1.discordapp.net',
        'images-ext-2.discordapp.net'
    ]
    
    # Supported file extensions (user uploads only)
    SUPPORTED_EXTENSIONS = {
        # Images
        'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg',
        # Videos
        'mp4', 'mov', 'webm', 'avi', 'mkv', 'flv', 'm4v', 'wmv',
        # Documents
        'pdf', 'doc', 'docx', 'txt', 'md', 'csv', 'xls', 'xlsx', 'ppt', 'pptx',
        # Archives
        'zip', 'rar', '7z', 'tar', 'gz',
        # Audio
        'mp3', 'wav', 'ogg', 'flac', 'm4a',
        # Code
        'py', 'js', 'html', 'css', 'json', 'xml', 'yaml', 'yml',
        # Other
        'iso', 'exe', 'apk', 'dmg'
    }
    
    @staticmethod
    def validate(attachment_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate an attachment
        
        Args:
            attachment_data: Dictionary with attachment fields
            
        Returns:
            (is_valid, errors) tuple
        """
        errors = []
        
        # 1. Required fields
        required_fields = ['filename', 'url', 'size']
        for field in required_fields:
            if not attachment_data.get(field):
                errors.append(f"missing_{field}")
        
        # 2. URL validation (must be Discord CDN)
        url = attachment_data.get('url', '')
        if url:
            is_valid_cdn = any(domain in url for domain in AttachmentValidator.VALID_CDN_DOMAINS)
            if not is_valid_cdn:
                errors.append("invalid_cdn_url")
                logger.warning(f"Attachment has non-Discord CDN URL: {url}")
        
        # 3. File size validation
        size = attachment_data.get('size', 0)
        try:
            size = int(size)
            if size > AttachmentValidator.MAX_FILE_SIZE:
                errors.append("file_too_large")
                logger.warning(f"Attachment too large: {size} bytes ({size / 1024 / 1024:.2f} MB)")
            elif size <= 0:
                errors.append("invalid_file_size")
        except (ValueError, TypeError):
            errors.append("invalid_file_size_type")
        
        # 4. Filename validation
        filename = attachment_data.get('filename', '')
        if filename:
            # Check for valid characters
            if not re.match(r'^[a-zA-Z0-9_\-. ()]+\.[a-zA-Z0-9]+$', filename):
                # Allow most characters but warn about special ones
                if re.search(r'[<>:"|?*\\/]', filename):
                    errors.append("invalid_filename_characters")
            
            # Check extension
            extension = filename.split('.')[-1].lower() if '.' in filename else ''
            if extension and extension not in AttachmentValidator.SUPPORTED_EXTENSIONS:
                # Not an error, just a warning - we'll still try to download
                logger.info(f"Unsupported file extension: {extension} (file: {filename})")
        
        # 5. Dimensions validation (for images/videos)
        for dim_field in ['width', 'height']:
            value = attachment_data.get(dim_field)
            if value is not None:
                try:
                    if int(value) <= 0:
                        errors.append(f"invalid_{dim_field}")
                except (ValueError, TypeError):
                    errors.append(f"invalid_{dim_field}_type")
        
        is_valid = len(errors) == 0
        
        if not is_valid:
            logger.debug(f"Attachment validation failed: {errors}")
        
        return is_valid, errors
    
    @staticmethod
    def is_downloadable(attachment_data: Dict[str, Any]) -> bool:
        """
        Check if an attachment should be downloaded
        (Excludes external links, oversized files, etc.)
        
        Args:
            attachment_data: Dictionary with attachment fields
            
        Returns:
            True if should be downloaded
        """
        is_valid, errors = AttachmentValidator.validate(attachment_data)
        
        # Don't download if validation failed critically
        critical_errors = {'missing_url', 'invalid_cdn_url', 'file_too_large'}
        if any(err in critical_errors for err in errors):
            return False
        
        return True
    
    @staticmethod
    def get_file_category(filename: str) -> str:
        """
        Categorize file by extension
        
        Returns:
            'image', 'video', 'document', 'archive', 'audio', 'code', or 'other'
        """
        extension = filename.split('.')[-1].lower() if '.' in filename else ''
        
        categories = {
            'image': {'png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg'},
            'video': {'mp4', 'mov', 'webm', 'avi', 'mkv', 'flv', 'm4v', 'wmv'},
            'document': {'pdf', 'doc', 'docx', 'txt', 'md', 'csv', 'xls', 'xlsx', 'ppt', 'pptx'},
            'archive': {'zip', 'rar', '7z', 'tar', 'gz'},
            'audio': {'mp3', 'wav', 'ogg', 'flac', 'm4a'},
            'code': {'py', 'js', 'html', 'css', 'json', 'xml', 'yaml', 'yml'}
        }
        
        for category, extensions in categories.items():
            if extension in extensions:
                return category
        
        return 'other'
