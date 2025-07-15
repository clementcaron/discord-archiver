"""Progress management utilities."""

import json
import os
import datetime as dt
from typing import Set, List, Tuple

import config

def save_progress(hits: List[Tuple], processed_channels: Set[int]) -> None:
    """Save current progress to resume if interrupted."""
    progress = {
        "hits": hits,
        "processed_channels": list(processed_channels),
        "timestamp": dt.datetime.now().isoformat()
    }
    with open(config.RESUME_FILE, "w", encoding="utf-8") as f:
        json.dump(progress, f, indent=2)

def load_progress() -> Tuple[List[Tuple], Set[int], bool]:
    """Load previous progress if available. Returns (hits, processed_channels, was_loaded)."""
    try:
        with open(config.RESUME_FILE, "r", encoding="utf-8") as f:
            progress = json.load(f)
        
        hits = progress.get("hits", [])
        processed_channels = set(progress.get("processed_channels", []))
        
        print(f"📁 Resumed from previous scan: {len(hits)} hits, {len(processed_channels)} channels completed")
        return hits, processed_channels, True
    
    except FileNotFoundError:
        return [], set(), False
    
    except json.JSONDecodeError:
        print("⚠️  Corrupted progress file, starting fresh")
        return [], set(), False

def cleanup_progress() -> None:
    """Remove progress file after successful completion."""
    try:
        os.remove(config.RESUME_FILE)
    except FileNotFoundError:
        pass
