"""
Data validators for Discord Archiver
Ensures message and attachment data quality for archival storage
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
    """Validates message data for archival quality"""
    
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
    
