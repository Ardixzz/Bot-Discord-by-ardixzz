import aiohttp
import asyncio
import urllib.parse
import logging
from config import CLR_CYAN, CLR_GREEN, CLR_YELLOW, CLR_RED, CLR_MAGENTA, CLR_BOLD, CLR_RESET, THERESAV_API_KEY
from core.cache import get_cached_track, set_cached_track

try:
    import yt_dlp
    HAS_YTDLP = True
except ImportError:
    HAS_YTDLP = False

logger = logging.getLogger(__name__)

YTDL_OPTIONS = {
    'format': 'bestaudio/best',
    'extract_flat': False,
    'noplaylist': True,
    'nocheckcertificate': True,
    'ignoreerrors': False,
    'logtostderr': False,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'ytsearch1',
    'source_address': '0.0.0.0',
    'http_headers': {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': '*/*',
        'Accept-Language': 'en-US,en;q=0.9',
    }
}

def _yt_dlp_extract_sync(query: str):
    """Ekstraksi audio langsung di server VPS / Pterodactyl via yt-dlp secara lokal (TIER 1)."""
    search = f"ytsearch1:{query}" if not query.startswith(('http://', 'https://')) else query
    with yt_dlp.YoutubeDL(YTDL_OPTIONS) as ydl:
        info = ydl.extract_info(search, download=False)
        if not info:
            return None
        if 'entries' in info and len(info['entries']) > 0:
            info = info['entries'][0]

        audio_url = info.get('url')
        if not audio_url:
            return None

        dur_val = info.get('duration', 0)
        m, s = divmod(int(dur_val), 60) if dur_val else (0, 0)
        duration_str = f"{m:02d}:{s:02d}" if dur_val else "-"

        headers = info.get('http_headers') or {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }

        return {
            'title': info.get('title', query),
            'url': info.get('webpage_url') or info.get('url') or search,
            'audio_url': audio_url,
            'author': info.get('uploader') or info.get('artist') or 'YouTube Music',
            'duration': duration_str,
            'views': str(info.get('view_count', '-')),
            'thumbnail': info.get('thumbnail', ''),
            'http_headers': headers
        }

async def fetch_from_local_ytdlp(query: str):
    """Async wrapper untuk mengekstrak stream audio langsung di server Pterodactyl/VPS."""
    if not HAS_YTDLP:
        return None
    try:
        res = await asyncio.to_thread(_yt_dlp_extract_sync, query)
        if res and res.get('audio_url'):
            print(f"{CLR_GREEN} ⚡ [LOCAL SERVER DIRECT YT-DLP]{CLR_RESET} Title: {CLR_BOLD}{res['title']}{CLR_RESET} | Duration: {res['duration']}")
            return res
    except Exception as e:
        logger.debug(f"Local yt-dlp extraction exception: {e}")
    return None

async def fetch_from_azbry_ytplay2(session: aiohttp.ClientSession, query: str):
    """Mengambil metadata & link stream MP3 dari Azbry ytplay2 (API UTAMA)."""
    azbry_url = f"https://api.azbry.com/api/download/ytplay2?q={urllib.parse.quote(query)}"
    try:
        async with session.get(azbry_url, ssl=False, timeout=aiohttp.ClientTimeout(total=6)) as resp:
            if resp.status == 200:
                data = await resp.json()
                if isinstance(data, dict) and data.get("status") is True and "result" in data:
                    res = data["result"]
                    audio_url = res.get("download")
                    if audio_url:
                        title = res.get("title") or query
                        author = res.get("channel") or "YouTube Music"
                        dur_val = res.get("duration")
                        if isinstance(dur_val, int) and dur_val > 0:
                            m, s = divmod(dur_val, 60)
                            duration = f"{m:02d}:{s:02d}"
                        elif isinstance(dur_val, str) and dur_val != "0":
                            duration = dur_val
                        else:
                            duration = "-"

                        thumbnail = res.get("thumbnail") or ""
                        yt_url = res.get("url") or f"https://www.youtube.com/watch?v={res.get('videoId', '')}"

                        print(f"{CLR_GREEN} ✔ [AZBRY API 1 SUCCESS]{CLR_RESET} Title: {CLR_BOLD}{title}{CLR_RESET} | Duration: {duration}")
                        return {
                            'title': title,
                            'url': yt_url,
                            'audio_url': audio_url,
                            'author': author,
                            'duration': duration,
                            'views': '-',
                            'thumbnail': thumbnail
                        }
    except Exception as e:
        logger.debug(f"Azbry API 1 Exception: {e}")
    return None

async def fetch_from_azbry_ytplay(session: aiohttp.ClientSession, query: str):
    """Mengambil metadata & link stream MP3 dari Azbry ytplay (API CADANGAN 1)."""
    azbry_url = f"https://api.azbry.com/api/download/ytplay?q={urllib.parse.quote(query)}"
    try:
        async with session.get(azbry_url, ssl=False, timeout=aiohttp.ClientTimeout(total=8)) as resp:
            if resp.status == 200:
                data = await resp.json()
                if isinstance(data, dict) and data.get("status") is True and "result" in data:
                    res = data["result"]
                    audio_url = res.get("download")
                    if audio_url:
                        title = res.get("title") or query
                        author = res.get("channel") or "YouTube Music"
                        duration = str(res.get("duration") or "-")
                        thumbnail = res.get("thumbnail") or ""
                        yt_url = res.get("url") or f"https://www.youtube.com/watch?v={res.get('videoId', '')}"

                        print(f"{CLR_GREEN} ✔ [AZBRY API 2 SUCCESS]{CLR_RESET} Title: {CLR_BOLD}{title}{CLR_RESET} | Duration: {duration}")
                        return {
                            'title': title,
                            'url': yt_url,
                            'audio_url': audio_url,
                            'author': author,
                            'duration': duration,
                            'views': '-',
                            'thumbnail': thumbnail
                        }
    except Exception as e:
        logger.debug(f"Azbry API 2 Exception: {e}")
    return None

async def fetch_from_vreden_or_alwayscodex(session: aiohttp.ClientSession, query: str):
    """Mengambil metadata dari Vreden & AlwaysCodex API secara paralel."""
    encoded_q = urllib.parse.quote(query)
    fallback_apis = [
        f"https://api.vreden.web.id/api/ytplay?query={encoded_q}",
        f"https://api.alwayscodex.my.id/api/downloader/ytplay?query={encoded_q}"
    ]

    async def _fetch_single(url):
        try:
            async with session.get(url, ssl=False, timeout=aiohttp.ClientTimeout(total=6)) as resp:
                if resp.status == 200:
                    res_json = await resp.json()
                    res_data = res_json.get("result") or res_json.get("data")
                    if res_data and isinstance(res_data, dict):
                        audio_url = (
                            res_data.get("downloadUrl") or res_data.get("download") or 
                            res_data.get("url") or res_data.get("audio") or 
                            (res_data.get("music") if isinstance(res_data.get("music"), str) else None)
                        )
                        if isinstance(audio_url, dict):
                            audio_url = audio_url.get("url") or audio_url.get("download")

                        if audio_url:
                            print(f"{CLR_GREEN} ✔ [FALLBACK API SUCCESS]{CLR_RESET} Title: {CLR_BOLD}{res_data.get('title', query)}{CLR_RESET}")
                            return {
                                'title': res_data.get('title', query),
                                'url': res_data.get('url', f"https://www.youtube.com/results?search_query={encoded_q}"),
                                'audio_url': audio_url,
                                'author': res_data.get('author') or res_data.get('channel') or 'YouTube Music',
                                'duration': str(res_data.get('duration') or res_data.get('timestamp') or '-'),
                                'views': str(res_data.get('views') or '-'),
                                'thumbnail': res_data.get('thumbnail') or res_data.get('image') or ''
                            }
        except Exception:
            pass
        return None

    tasks = [asyncio.create_task(_fetch_single(u)) for u in fallback_apis]
    for completed in asyncio.as_completed(tasks):
        result = await completed
        if result:
            for t in tasks:
                t.cancel()
            return result
    return None

async def fetch_from_theresav_api(session: aiohttp.ClientSession, query: str):
    """Mengambil metadata & link stream MP3 dari Theresav API."""
    theresav_url = f"https://api.theresav.eu/api/download/play?query={urllib.parse.quote(query)}"
    headers = {
        'x-apikey': THERESAV_API_KEY,
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'
    }
    try:
        async with session.get(theresav_url, headers=headers, ssl=False, timeout=aiohttp.ClientTimeout(total=6)) as resp:
            if resp.status == 200:
                data = await resp.json()
                if isinstance(data, dict) and data.get("status") is False:
                    return None

                res = data.get("result") or data.get("data") or data
                if isinstance(res, list) and len(res) > 0:
                    res = res[0]
                
                audio_url = None
                if isinstance(res, dict):
                    audio_url = (
                        res.get("download") or res.get("download_url") or 
                        res.get("audio_url") or res.get("audio") or res.get("url") or 
                        res.get("link") or res.get("mp3") or res.get("stream")
                    )
                    if isinstance(audio_url, dict):
                        audio_url = audio_url.get("url") or audio_url.get("link") or audio_url.get("download")
                elif isinstance(res, str) and res.startswith("http"):
                    audio_url = res

                if audio_url:
                    title = (res.get("title") or res.get("name") or query) if isinstance(res, dict) else query
                    author = (res.get("author") or res.get("channel") or res.get("artist") or "Theresav Music") if isinstance(res, dict) else "Theresav Music"
                    duration = str(res.get("duration") or res.get("timestamp") or "-") if isinstance(res, dict) else "-"
                    thumbnail = (res.get("thumbnail") or res.get("thumb") or res.get("image") or "") if isinstance(res, dict) else ""
                    yt_url = (res.get("url") or res.get("link") or f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}") if isinstance(res, dict) else audio_url

                    print(f"{CLR_GREEN} ✔ [THERESAV SUCCESS]{CLR_RESET} Title: {CLR_BOLD}{title}{CLR_RESET}")
                    return {
                        'title': title,
                        'url': yt_url if isinstance(yt_url, str) and yt_url.startswith("http") else audio_url,
                        'audio_url': audio_url,
                        'author': author,
                        'duration': duration,
                        'views': res.get('views', '-') if isinstance(res, dict) else '-',
                        'thumbnail': thumbnail
                    }
    except Exception as e:
        logger.debug(f"Theresav API Exception: {e}")
    return None

async def get_audio_track(session: aiohttp.ClientSession, query: str):
    """
    Parallel Audio Resolution Engine:
    - Tier 1: Local yt-dlp Direct Extraction (Pemrosesan Lokal Pterodactyl/VPS).
    - Tier 2: Azbry API 1 & 2 (Parallel Race Fallback jika lokal gagal/terblokir).
    - Tier 3: Theresav & Vreden API (Final Fallback).
    """
    search_query = query.strip()

    cached = await get_cached_track(search_query)
    if cached:
        print(f"{CLR_MAGENTA} ⚡ [CACHE HIT]{CLR_RESET} Using cached audio for: {CLR_BOLD}'{search_query}'{CLR_RESET}")
        return cached

    print(f"{CLR_CYAN} 🌐 [RESOLVER ENGINE]{CLR_RESET} Resolving track: {CLR_BOLD}'{search_query}'{CLR_RESET} ...")

    # TIER 1: Local Server Processing via yt-dlp (Proses Lokal)
    local_res = await fetch_from_local_ytdlp(search_query)
    if local_res:
        await set_cached_track(search_query, local_res)
        return local_res

    # TIER 2: Azbry API 1 & Azbry API 2 (Parallel Race Fallback)
    print(f"{CLR_YELLOW} 🔄 [FALLBACK API RACE]{CLR_RESET} Executing Azbry API fallback for: {CLR_BOLD}'{search_query}'{CLR_RESET}")
    group1_tasks = [
        asyncio.create_task(fetch_from_azbry_ytplay2(session, search_query)),
        asyncio.create_task(fetch_from_azbry_ytplay(session, search_query))
    ]

    for completed in asyncio.as_completed(group1_tasks):
        res = await completed
        if res:
            for t in group1_tasks:
                t.cancel()
            await set_cached_track(search_query, res)
            return res

    # TIER 3: Theresav & Vreden APIs (Final Fallback)
    print(f"{CLR_YELLOW} 🔄 [FALLBACK PARALLEL]{CLR_RESET} Executing final fallback APIs for: {CLR_BOLD}'{search_query}'{CLR_RESET}")
    group2_tasks = [
        asyncio.create_task(fetch_from_vreden_or_alwayscodex(session, search_query)),
        asyncio.create_task(fetch_from_theresav_api(session, search_query))
    ]

    for completed in asyncio.as_completed(group2_tasks):
        res = await completed
        if res:
            for t in group2_tasks:
                t.cancel()
            await set_cached_track(search_query, res)
            return res

    return None

def _yt_dlp_search_sync(query: str, limit: int = 5):
    """Mencari hingga `limit` pilihan lagu secara lokal menggunakan yt-dlp di homelab."""
    search = f"ytsearch{limit}:{query}"
    with yt_dlp.YoutubeDL({'extract_flat': True, 'quiet': True, 'no_warnings': True}) as ydl:
        info = ydl.extract_info(search, download=False)
        if not info or 'entries' not in info:
            return []
        output = []
        for entry in info['entries']:
            dur_val = entry.get('duration', 0)
            m, s = divmod(int(dur_val), 60) if dur_val else (0, 0)
            dur_str = f"{m:02d}:{s:02d}" if dur_val else "-"
            output.append({
                'title': entry.get('title', query),
                'query': entry.get('title', query),
                'duration': dur_str
            })
        return output

async def fetch_search_results(session: aiohttp.ClientSession, query: str, limit: int = 5):
    """Mencari hingga 5 hasil pencarian lagu untuk m!search secara LOKAL (yt-dlp Tier 1)."""
    if HAS_YTDLP:
        try:
            local_results = await asyncio.to_thread(_yt_dlp_search_sync, query, limit)
            if local_results:
                return local_results
        except Exception as e:
            logger.debug(f"Local yt-dlp search exception: {e}")

    # Fallback ke external API jika local search gagal
    spotify_api = f"https://api.alwayscodex.my.id/api/search/spotify?query={urllib.parse.quote(query)}&limit={limit}"
    try:
        async with session.get(spotify_api, timeout=aiohttp.ClientTimeout(total=6)) as resp:
            if resp.status == 200:
                res = await resp.json()
                results = res.get("result", [])
                if results and isinstance(results, list):
                    output = []
                    for item in results[:limit]:
                        sp_title = item.get("title", "")
                        sp_artist = item.get("artist", "")
                        q_str = f"{sp_artist} - {sp_title}".strip(" -")
                        output.append({
                            "title": q_str,
                            "query": q_str,
                            "duration": item.get("duration", "-")
                        })
                    if output:
                        return output
    except Exception as e:
        logger.debug(f"Search Spotify API Error: {e}")

    single = await get_audio_track(session, query)
    return [single] if single else []
