import aiohttp
import urllib.parse
import re
import logging

logger = logging.getLogger(__name__)

def clean_song_title(title: str) -> str:
    """Membersihkan judul lagu dari teks pengotor YouTube seperti (Official Lyric Video), [HD], MV, dll."""
    if not title:
        return ""
    cleaned = re.sub(r'[\(\[\{].*?(official|lyric|video|audio|mv|hd|4k|remastered|version|visualizer|full|lirik).*?[\)\]\}]', '', title, flags=re.IGNORECASE)
    cleaned = re.sub(r'\b(official music video|official video|lyric video|official audio|audio|music video|mv|hd|4k|lirik video)\b', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip(" -|:")
    return cleaned if len(cleaned) > 2 else title

async def fetch_lyrics(session: aiohttp.ClientSession, query: str):
    """Mencari lirik lagu via LRCLIB & Direct Scraper (Tier 1 Utama) dan Azbry/Vreden (Tier 2 Backup)."""
    clean_q = clean_song_title(query)
    search_queries = [clean_q]
    if clean_q != query:
        search_queries.append(query)

    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}

    for q in search_queries:
        encoded_q = urllib.parse.quote(q)

        # 1. TIER 1 LOKAL & PUBLIC ENGINE: LRCLIB Open Database
        url_lrclib = f"https://lrclib.net/api/search?q={encoded_q}"
        try:
            async with session.get(url_lrclib, headers=headers, ssl=False, timeout=aiohttp.ClientTimeout(total=6)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    if data and isinstance(data, list):
                        for item in data:
                            lyrics = item.get('plainLyrics')
                            if lyrics:
                                return {
                                    'trackName': item.get('trackName', q),
                                    'artistName': item.get('artistName', ''),
                                    'lyrics': lyrics
                                }
        except Exception as e:
            logger.debug(f"LRCLIB Lyrics Error: {e}")

        # 2. TIER 1 LOKAL SCRAPER: Google Lyrics Direct Scraper
        google_url = f"https://www.google.com/search?q={urllib.parse.quote('lirik lagu ' + q)}&hl=id"
        try:
            async with session.get(google_url, headers=headers, timeout=aiohttp.ClientTimeout(total=6)) as resp:
                if resp.status == 200:
                    html_text = await resp.text()
                    # Pattern matching for Google Lyrics box
                    matches = re.findall(r'<div class="[^"]*" data-lyricid="[^"]*">(.*?)</div>', html_text, re.DOTALL)
                    if matches:
                        clean_lyrics = re.sub(r'<br\s*/?>', '\n', matches[0])
                        clean_lyrics = re.sub(r'<[^>]+>', '', clean_lyrics).strip()
                        if len(clean_lyrics) > 50:
                            return {
                                'trackName': q,
                                'artistName': '',
                                'lyrics': clean_lyrics
                            }
        except Exception as e:
            logger.debug(f"Google Lyrics Scraper Error: {e}")

        # 3. TIER 2 BACKUP: Azbry Lyrics API
        url_azbry = f"https://api.azbry.com/api/search/lyrics?q={encoded_q}"
        try:
            async with session.get(url_azbry, headers=headers, ssl=False, timeout=aiohttp.ClientTimeout(total=6)) as resp:
                if resp.status == 200:
                    res_json = await resp.json()
                    result = res_json.get('result') or res_json.get('data')
                    if result and isinstance(result, dict):
                        lyrics = result.get('lyrics') or result.get('plainLyrics') or result.get('lirik')
                        if lyrics:
                            return {
                                'trackName': result.get('title') or result.get('song') or q,
                                'artistName': result.get('artist') or result.get('channel') or '',
                                'lyrics': lyrics
                            }
        except Exception as e:
            logger.debug(f"Azbry Lyrics Error: {e}")

        # 4. TIER 2 BACKUP: Vreden Lyrics API
        url_vreden = f"https://api.vreden.web.id/api/lirik?query={encoded_q}"
        try:
            async with session.get(url_vreden, headers=headers, ssl=False, timeout=aiohttp.ClientTimeout(total=6)) as resp:
                if resp.status == 200:
                    res_json = await resp.json()
                    result = res_json.get('result') or res_json.get('data')
                    if result:
                        lyrics = result.get('lyrics') or result.get('lirik') if isinstance(result, dict) else (result if isinstance(result, str) else None)
                        if lyrics:
                            return {
                                'trackName': q,
                                'artistName': '',
                                'lyrics': lyrics
                            }
        except Exception as e:
            logger.debug(f"Vreden Lyrics Error: {e}")

    return None
