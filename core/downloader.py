from __future__ import annotations

import asyncio
import hashlib
import logging
from pathlib import Path
from typing import Optional

import aiofiles
import aiohttp
import discord

import environment
from core.models import AttachmentModel

logger = logging.getLogger(__name__)


class MediaDownloader:
    """Handles asynchronous media downloads from Discord"""
    
    def __init__(self, session: Optional[aiohttp.ClientSession] = None):
        """Initialize downloader with an optional HTTP session"""
        self.session = session
        self._own_session = False
        
    async def __aenter__(self) -> MediaDownloader:
        if not self.session:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=60),
                headers={'User-Agent': 'DiscordArchiver/1.0'}
            )
            self._own_session = True
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._own_session and self.session:
            await self.session.close()
            
    async def download(self, attachment: discord.Attachment, message_id: int) -> AttachmentModel:
        """
        Download a Discord attachment and return an AttachmentModel
        """
        model = AttachmentModel(
            message_id=message_id,
            filename=attachment.filename,
            original_url=attachment.url,
            url=attachment.url,
            content_type=attachment.content_type,
            file_extension=attachment.filename.split('.')[-1].lower() if '.' in attachment.filename else None,
            size_bytes=attachment.size,
            width=attachment.width,
            height=attachment.height,
            downloaded=False
        )
        
        if not environment.download_media():
            return model
            
        try:
            target_folder = environment.get_media_folder(attachment.filename)
            target_folder.mkdir(parents=True, exist_ok=True)
            
            # Create safe, unique filename
            safe_name = "".join(c for c in attachment.filename if c.isalnum() or c in '._- ').strip()
            if len(safe_name) > 200:
                name, ext = safe_name.rsplit('.', 1) if '.' in safe_name else (safe_name, '')
                safe_name = name[:190] + (f'.{ext}' if ext else '')
            
            final_filename = f"{message_id}_{safe_name}"
            target_path = target_folder / final_filename
            
            if not self.session:
                raise RuntimeError("HTTP session not initialized")
                
            async with self.session.get(attachment.url) as response:
                if response.status != 200:
                    model.download_error = f"HTTP {response.status}"
                    return model
                    
                sha256 = hashlib.sha256()
                async with aiofiles.open(target_path, 'wb') as f:
                    async for chunk in response.content.iter_chunked(8192):
                        await f.write(chunk)
                        sha256.update(chunk)
                        
                model.local_path = str(target_path.relative_to(environment.archive_path()))
                model.checksum = sha256.hexdigest()
                model.downloaded = True
                
                logger.debug(f"Downloaded: {attachment.filename}")
                
        except Exception as e:
            logger.error(f"Error downloading {attachment.filename}: {e}")
            model.download_error = str(e)
            
        return model
