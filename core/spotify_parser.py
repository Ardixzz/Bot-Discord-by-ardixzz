import aiohttp
import re
import json
import base64
import urllib.parse
import logging

logger = logging.getLogger(__name__)

async def parse_spotify_url(session: aiohttp.ClientSession, url: str):
    """Ekstrak metadata & daftar lagu dari URL Spotify (Track, Playlist, Album, atau URI)."""
    clean_url = url.strip()
    if 'spotify:track:' in clean_url:
        tid = clean_url.split(':')[-1]
        clean_url = f'https://open.spotify.com/track/{tid}'
    elif 'spotify:playlist:' in clean_url:
        pid = clean_url.split(':')[-1]
        clean_url = f'https://open.spotify.com/playlist/{pid}'
    elif 'spotify:album:' in clean_url:
        aid = clean_url.split(':')[-1]
        clean_url = f'https://open.spotify.com/album/{aid}'

    clean_url_no_query = clean_url.split('?')[0]

    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}

    # Strategy 1: Spotify oEmbed for Single Tracks
    if '/track/' in clean_url_no_query:
        try:
            oembed_url = f"https://open.spotify.com/oembed?url={urllib.parse.quote(clean_url_no_query)}"
            async with session.get(oembed_url, headers=headers, timeout=aiohttp.ClientTimeout(total=6)) as resp:
                if resp.status == 200:
                    oembed_data = await resp.json()
                    title = oembed_data.get('title', '')
                    artist = oembed_data.get('author_name', '')
                    if title:
                        query_str = f"{artist} - {title}".strip(" -")
                        return {
                            'type': 'track',
                            'entity_title': title,
                            'tracks': [{'title': title, 'artists': artist, 'query': query_str}]
                        }
        except Exception as e:
            logger.debug(f"Spotify oEmbed fallback failed: {e}")

    embed_url = None
    for item in ['/track/', '/playlist/', '/album/']:
        if item in clean_url_no_query:
            embed_url = clean_url_no_query.replace('open.spotify.com/', 'open.spotify.com/embed/')
            break

    if not embed_url:
        embed_url = clean_url_no_query

    html = ""
    try:
        async with session.get(embed_url, headers=headers, timeout=aiohttp.ClientTimeout(total=8)) as resp:
            if resp.status == 200:
                html = await resp.text()
    except Exception as e:
        logger.debug(f"Spotify Parser Fetch Error: {e}")

    if not html:
        try:
            async with session.get(clean_url_no_query, headers=headers, timeout=aiohttp.ClientTimeout(total=8)) as resp:
                if resp.status == 200:
                    html = await resp.text()
        except Exception as e:
            logger.debug(f"Spotify Parser Direct Fetch Error: {e}")

    if not html:
        return None

    # Parse JSON from standard script tags
    data = None
    match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(1))
        except Exception:
            pass

    if not data:
        match_init = re.search(r'<script id="initial-state" type="text/json">(.*?)</script>', html, re.DOTALL)
        if match_init:
            raw_str = match_init.group(1).strip()
            try:
                data = json.loads(raw_str)
            except Exception:
                try:
                    decoded = base64.b64decode(raw_str).decode('utf-8')
                    data = json.loads(decoded)
                except Exception:
                    pass

    if not data:
        for tag_id in ['session', 'resource', '__SPOTIFY_STATE__']:
            match_tag = re.search(rf'<script id="{tag_id}" type="application/json">(.*?)</script>', html, re.DOTALL)
            if match_tag:
                try:
                    data = json.loads(match_tag.group(1))
                    break
                except Exception:
                    pass

    if data:
        entity = data.get('props', {}).get('pageProps', {}).get('state', {}).get('data', {}).get('entity', {})
        if not entity:
            entity = data.get('entity', {}) or data.get('state', {}).get('data', {}).get('entity', {})

        if entity:
            entity_title = entity.get('title') or entity.get('name') or 'Spotify'
            if entity.get('type') == 'track' or ('trackList' not in entity and 'tracks' not in entity):
                artists = entity.get('artists') or entity.get('subtitle') or ''
                if isinstance(artists, list):
                    artists = ', '.join([a.get('name', '') for a in artists if isinstance(a, dict)])
                title = entity.get('title') or entity.get('name')
                if title:
                    query_str = f"{artists} - {title}".strip(" -")
                    return {
                        'type': 'track',
                        'entity_title': entity_title,
                        'tracks': [{'title': title, 'artists': artists, 'query': query_str}]
                    }
            else:
                track_list = entity.get('trackList') or entity.get('tracks', [])
                tracks = []
                for t in track_list:
                    if isinstance(t, dict):
                        t_title = t.get('title') or t.get('name')
                        t_artists = t.get('subtitle') or t.get('artists') or ''
                        if isinstance(t_artists, list):
                            t_artists = ', '.join([a.get('name', '') for a in t_artists if isinstance(a, dict)])
                        if t_title:
                            query_str = f"{t_artists} - {t_title}".strip(" -")
                            tracks.append({'title': t_title, 'artists': t_artists, 'query': query_str})
                if tracks:
                    return {
                        'type': 'playlist' if '/playlist/' in clean_url_no_query else 'album',
                        'entity_title': entity_title,
                        'tracks': tracks
                    }

    # Strategy 4: Fallback HTML Scraping via Regex for tracks in Spotify Embed
    tracks = []
    track_matches = re.findall(r'"name":"([^"]+)","artists":\[(.*?)\]', html)
    if track_matches:
        for title, artist_block in track_matches:
            artist_names = re.findall(r'"name":"([^"]+)"', artist_block)
            artists_str = ", ".join(artist_names) if artist_names else ""
            query_str = f"{artists_str} - {title}".strip(" -")
            tracks.append({'title': title, 'artists': artists_str, 'query': query_str})

    seen = set()
    unique_tracks = []
    for t in tracks:
        key = (t['title'], t['artists'])
        if key not in seen:
            seen.add(key)
            unique_tracks.append(t)

    entity_title = 'Spotify Playlist'
    og_title_match = re.search(r'<meta property="og:title" content="([^"]+)"', html)
    if og_title_match:
        entity_title = og_title_match.group(1)

    if unique_tracks:
        return {
            'type': 'playlist' if '/playlist/' in clean_url_no_query else ('album' if '/album/' in clean_url_no_query else 'track'),
            'entity_title': entity_title,
            'tracks': unique_tracks
        }

    return None
