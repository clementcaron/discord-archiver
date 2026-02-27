"""
Data validators for Discord Archiver
Ensures message and attachment data quality for RAG ingestion
"""
from __future__ import annotations

import logging
import re
from typing import List, Tuple, Dict, Any
from datetime import datetime

from pydantic import ValidationError
from core.models import MessageModel, AttachmentModel

logger = logging.getLogger(__name__)


class MessageValidator:
    """Validates message data for RAG-ready quality"""
    
    @staticmethod
    def validate(message_data: dict) -> Tuple[bool, List[str]]:
        """
        Validate a message for data quality
        
        Args:
            message_data: Dictionary with message fields
            
        Returns:
            (is_valid, errors) tuple
        """
        errors = []
        try:
            MessageModel(**message_data)
        except ValidationError as e:
            for error in e.errors():
                # Pydantic error location is a tuple, take the first element for field name
                field_name = error['loc'][0] if error['loc'] else 'unknown'
                errors.append(f"{field_name}_{error['type']}")
        
        # Additional custom quality checks can go here
        content = message_data.get('content', '')
        # Assuming MAX_CONTENT_LENGTH is now a custom rule or defined elsewhere if not in Pydantic model
        # If the Pydantic model handles max length, this check might be redundant.
        # For now, keeping it as a custom rule as per instruction.
        if content and len(content) > 10000: # This value should ideally come from a constant or config
            errors.append("content_too_long")
            logger.warning(f"Message {message_data.get('id')} content too long: {len(content)} chars")
        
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
    
    @staticmethod
    def validate(attachment_data: dict) -> Tuple[bool, List[str]]:
        """
        Validate an attachment
        
        Args:
            attachment_data: Dictionary with attachment fields
            
        Returns:
            (is_valid, errors) tuple
        """
        errors = []
        try:
            AttachmentModel(**attachment_data)
        except ValidationError as e:
            for error in e.errors():
                # Pydantic error location is a tuple, take the first element for field name
                field_name = error['loc'][0] if error['loc'] else 'unknown'
                errors.append(f"{field_name}_{error['type']}")
        
        # Custom business rules
        url = attachment_data.get('url', '')
        if url and not any(domain in url for domain in AttachmentValidator.VALID_CDN_DOMAINS):
            errors.append("invalid_cdn_url")
            logger.warning(f"Attachment has non-Discord CDN URL: {url}")
            
        size = attachment_data.get('size', 0) # Assuming 'size' is the key, not 'size_bytes' as in instruction
        if size > AttachmentValidator.MAX_FILE_SIZE:
            errors.append("file_too_large")
            logger.warning(f"Attachment too large: {size} bytes ({size / 1024 / 1024:.2f} MB)")
            
        is_valid = len(errors) == 0
        if not is_valid:
            logger.debug(f"Attachment validation failed: {errors}")
            
        return is_valid, errors
    
    @staticmethod
    def is_downloadable(attachment_data: dict) -> bool:
        """
        Check if an attachment should be downloaded
        """
        is_valid, errors = AttachmentValidator.validate(attachment_data)
        # Update critical_errors to match Pydantic error naming convention
        critical_errors = {'url_missing', 'invalid_cdn_url', 'file_too_large'}
        return not any(err in critical_errors for err in errors)
    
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
