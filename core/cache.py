from cachetools import TTLCache
import asyncio
import time

# Global in-memory cache dengan TTL 1 jam (max 500 entry)
_audio_cache = TTLCache(maxsize=500, ttl=3600)
_cache_lock = asyncio.Lock()

async def get_cached_track(query: str):
    """Mengambil track data dari TTLCache (Thread/Coroutine Safe)."""
    q = query.strip().lower()
    async with _cache_lock:
        if q in _audio_cache:
            data = _audio_cache[q]
            if isinstance(data, dict):
                return data.copy()
    return None

async def set_cached_track(query: str, data: dict):
    """Menyimpan track data ke TTLCache."""
    if not data or not data.get('audio_url'):
        return
    q = query.strip().lower()
    async with _cache_lock:
        _audio_cache[q] = data.copy()
        if data.get('title'):
            t_q = data['title'].strip().lower()
            _audio_cache[t_q] = data.copy()
