import aiohttp
import urllib.parse
import random
import json
import os
import logging
from config import CLR_CYAN, CLR_GREEN, CLR_RED, CLR_MAGENTA, CLR_RESET, CLR_BOLD
from core.lyrics import clean_song_title
from core.audio_resolver import get_audio_track
from core.music_queue import MusicQueue

logger = logging.getLogger(__name__)

SIMILAR_ARTISTS_MAP = {}
SIMILAR_ARTISTS_FILE = os.path.join("data", "similar_artists.json")

def load_similar_artists():
    global SIMILAR_ARTISTS_MAP
    if os.path.exists(SIMILAR_ARTISTS_FILE):
        try:
            with open(SIMILAR_ARTISTS_FILE, "r", encoding="utf-8") as f:
                SIMILAR_ARTISTS_MAP = json.load(f)
        except Exception as e:
            logger.error(f"Gagal memuat {SIMILAR_ARTISTS_FILE}: {e}")

load_similar_artists()

INDO_POPULAR_SEEDS = [
    "HIVI!", "Tulus", "Mahalini", "Bernadya", "Nadin Amizah", "Tiara Andini",
    "Lyodra", "Judika", "Pamungkas", "Rizky Febian", "Juicy Luicy", "Feby Putri",
    "Sal Priadi", "Dewa 19", "Sheila On 7", "Raim Laode", "Yura Yunita",
    "Andmesh", "Fiersa Besari", "Raisa", "Afgan", "Glenn Fredly", "Fourtwnty",
    "Virgoun", "Last Child", "Kunto Aji", "Payung Teduh", "Armada", "Noah"
]

async def fetch_autoplay_recommendation(session: aiohttp.ClientSession, mq: MusicQueue):
    """Mencari lagu rekomendasi pintar berbasis Similar Artist Graph & Mood Alignment."""
    last_track = mq.last_played
    history = mq.played_history

    print(f"{CLR_CYAN} 📻 [AUTOPLAY SMART ENGINE]{CLR_RESET} Menganalisis rekomendasi lagu berikutnya...")

    clean_title = ""
    raw_artist = ""
    if last_track:
        full_title = last_track.get('title', '')
        clean_title = clean_song_title(full_title)
        raw_artist = last_track.get('author', '').strip()
        if '-' in full_title:
            parts = full_title.split('-', 1)
            raw_artist = parts[0].strip()
            clean_title = clean_song_title(parts[1])

    # Helper penolak lagu duplikat
    def is_duplicate(track_title, track_url=""):
        t_clean = clean_song_title(track_title).lower()
        if track_url and track_url in history:
            return True
        for h in history:
            h_clean = clean_song_title(str(h)).lower()
            if t_clean in h_clean or h_clean in t_clean:
                return True
        return False

    artist_key = raw_artist.lower()

    # 1. TIER 1: GRAPH-BASED SIMILAR ARTIST (Artis Sejenis Berdasarkan Suasana Lagu)
    similar_candidates = []
    for k, v in SIMILAR_ARTISTS_MAP.items():
        if k in artist_key or artist_key in k:
            similar_candidates.extend(v)
            break

    if similar_candidates:
        random.shuffle(similar_candidates)
        print(f"{CLR_MAGENTA} 🎯 [MOOD MATCH]{CLR_RESET} Artis '{raw_artist}' terdeteksi! Mencari dari artis sejenis: {similar_candidates[:3]}")
        for sim_artist in similar_candidates[:4]:
            query_str = f"lagu {sim_artist} populer"
            try:
                rec = await get_audio_track(session, query_str)
                if rec and not is_duplicate(rec['title'], rec.get('audio_url')):
                    print(f"{CLR_GREEN} 📻 [AUTOPLAY MATCH]{CLR_RESET} Relevan ('{raw_artist}' ➔ '{sim_artist}'): {CLR_BOLD}{rec['title']}{CLR_RESET}")
                    return rec
            except Exception as e:
                logger.debug(f"AutoPlay Tier 1 Error: {e}")

    # 2. TIER 2: TOP SONGS ARTIS TERAKHIR (Local Engine)
    if raw_artist and len(raw_artist) > 2:
        try:
            query_str = f"lagu {raw_artist} terpopuler"
            resolved = await get_audio_track(session, query_str)
            if resolved and not is_duplicate(resolved['title'], resolved.get('audio_url')):
                print(f"{CLR_GREEN} 📻 [AUTOPLAY SUCCESS]{CLR_RESET} Ditemukan dari Artis '{raw_artist}': {CLR_BOLD}{resolved['title']}{CLR_RESET}")
                return resolved
        except Exception as e:
            logger.debug(f"AutoPlay Tier 2 Error: {e}")

    # 3. TIER 3: INDO POPULAR SEEDS POOL
    shuffled_seeds = INDO_POPULAR_SEEDS.copy()
    random.shuffle(shuffled_seeds)
    for seed_artist in shuffled_seeds[:5]:
        if seed_artist.lower() not in artist_key:
            query_str = f"lagu {seed_artist} populer"
            try:
                rec = await get_audio_track(session, query_str)
                if rec and not is_duplicate(rec['title'], rec.get('audio_url')):
                    print(f"{CLR_GREEN} 📻 [AUTOPLAY SUCCESS]{CLR_RESET} Ditemukan dari Indo Popular Pool '{seed_artist}': {CLR_BOLD}{rec['title']}{CLR_RESET}")
                    return rec
            except Exception as e:
                logger.debug(f"AutoPlay Tier 3 Error: {e}")

    # 4. TIER 4: TRENDING POP INDONESIA QUERY FALLBACK
    fallback_queries = [
        "pop indonesia hits terpopuler",
        "lagu indonesia viral terbaru",
        "top hits indonesia akustik"
    ]
    random.shuffle(fallback_queries)
    for fq in fallback_queries:
        try:
            rec = await get_audio_track(session, fq)
            if rec and not is_duplicate(rec['title'], rec.get('audio_url')):
                print(f"{CLR_GREEN} 📻 [AUTOPLAY SUCCESS]{CLR_RESET} Ditemukan dari Trending Query '{fq}': {CLR_BOLD}{rec['title']}{CLR_RESET}")
                return rec
        except Exception as e:
            logger.debug(f"AutoPlay Tier 4 Error: {e}")

    return None
