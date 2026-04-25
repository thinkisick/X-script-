import json
import hashlib
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Any, Optional


CACHE_DIR = Path(".cache")


def _cache_path(key: str) -> Path:
    hashed = hashlib.sha256(key.encode()).hexdigest()
    return CACHE_DIR / f"{hashed}.json"


def get(key: str, ttl_hours: int = 24) -> Optional[Any]:
    path = _cache_path(key)
    if not path.exists():
        return None
    try:
        with open(path) as f:
            entry = json.load(f)
        cached_at = datetime.fromisoformat(entry["cached_at"])
        if datetime.utcnow() - cached_at > timedelta(hours=ttl_hours):
            path.unlink(missing_ok=True)
            return None
        return entry["data"]
    except Exception:
        return None


def set(key: str, data: Any) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(key)
    entry = {"cached_at": datetime.utcnow().isoformat(), "data": data}
    with open(path, "w") as f:
        json.dump(entry, f)


def clear_expired(ttl_hours: int = 24) -> int:
    if not CACHE_DIR.exists():
        return 0
    removed = 0
    for path in CACHE_DIR.glob("*.json"):
        try:
            with open(path) as f:
                entry = json.load(f)
            cached_at = datetime.fromisoformat(entry["cached_at"])
            if datetime.utcnow() - cached_at > timedelta(hours=ttl_hours):
                path.unlink()
                removed += 1
        except Exception:
            path.unlink(missing_ok=True)
            removed += 1
    return removed
