import os
import sys
import discord
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# Token Verification & Security Check
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()

if not DISCORD_TOKEN:
    print("\n\033[1;31m [CRITICAL ERROR] DISCORD_TOKEN tidak ditemukan di file .env!\033[0m")
    print("\033[1;33m Harap salin '.env.example' menjadi '.env' lalu isi DISCORD_TOKEN milikmu.\033[0m\n")
    sys.exit(1)

# Configuration Constants
DEFAULT_VOICE_CHANNEL_ID = os.getenv("DEFAULT_VOICE_CHANNEL_ID")
if DEFAULT_VOICE_CHANNEL_ID:
    try:
        DEFAULT_VOICE_CHANNEL_ID = int(DEFAULT_VOICE_CHANNEL_ID)
    except ValueError:
        DEFAULT_VOICE_CHANNEL_ID = None

THERESAV_API_KEY = os.getenv("THERESAV_API_KEY", "QhGCM").strip()

# Theme Colors (Discord Embeds)
COLOR_PRIMARY = discord.Color.from_rgb(88, 101, 242)   # Blurple Discord
COLOR_SUCCESS = discord.Color.from_rgb(87, 242, 135)   # Green
COLOR_ERROR = discord.Color.from_rgb(237, 66, 69)      # Red
COLOR_WARNING = discord.Color.from_rgb(254, 231, 92)   # Gold/Yellow

# ANSI Colors for Pterodactyl Console Logging
CLR_RESET   = "\033[0m"
CLR_BOLD    = "\033[1m"
CLR_CYAN    = "\033[1;36m"
CLR_GREEN   = "\033[1;32m"
CLR_YELLOW  = "\033[1;33m"
CLR_RED     = "\033[1;31m"
CLR_BLUE    = "\033[1;34m"
CLR_MAGENTA = "\033[1;35m"
CLR_GRAY    = "\033[1;30m"

def print_banner():
    banner = f"""
{CLR_CYAN}   ██████╗ ███████╗██╗     ███████╗████████╗██████╗  ██████╗ ████████╗
   ██╔══██╗██╔════╝██║     ██╔════╝╚══██╔══╝██╔══██╗██╔═══██╗╚══██╔══╝
   ██████╔╝█████╗  ██║     ███████╗   ██║   ██████╔╝██║   ██║   ██║   
   ██╔══██╗██╔══╝  ██║     ╚════██║   ██║   ██╔══██╗██║   ██║   ██║   
   ██████╔╝███████╗███████╗███████║   ██║   ██║  ██║╚██████╔╝   ██║   
   ╚═════╝ ╚══════╝╚══════╝╚══════╝   ╚═╝   ╚═╝  ╚═╝ ╚═════╝    ╚═╝   {CLR_RESET}
    {CLR_GREEN}✨ Music Bot Ardii — Discord Voice & Music 24/7 (Pro Edition) ✨{CLR_RESET}
    {CLR_GRAY}=================================================================={CLR_RESET}
"""
    print(banner)

# FFmpeg Low CPU & Low Latency Options
FFMPEG_OPTIONS = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 -reconnect_on_network_error 1 -reconnect_on_http_error 4xx,5xx -probesize 32768 -analyzeduration 0 -threads 1 -loglevel warning',
    'options': '-vn -bufsize 64k'
}

# Radio Stations 24/7
RADIO_STATIONS = {
    "lofi": {
        "title": "📻 Lofi Hip Hop Radio - Beats to Relax/Study to",
        "url": "https://stream.zeno.fm/752fd38nvy8uv",
        "fallback_url": "https://play.streamafrica.net/lofi",
        "author": "Lofi Girl 24/7",
        "duration": "LIVE",
        "thumbnail": "https://i.ytimg.com/vi/jfKfPfyJRdk/maxresdefault.jpg"
    },
    "indonesia": {
        "title": "📻 Radio Hits Pop Indonesia 24/7",
        "url": "https://stream.zeno.fm/5v5b2p331zruv",
        "author": "Indo Hits Station",
        "duration": "LIVE",
        "thumbnail": "https://i.imgur.com/5XgL2yH.png"
    },
    "chill": {
        "title": "📻 Chill & Deep House Radio 24/7",
        "url": "https://stream.zeno.fm/f3wvbbqmdg8uv",
        "author": "Chillout Lounge",
        "duration": "LIVE",
        "thumbnail": "https://i.imgur.com/8Q9Z5bJ.png"
    }
}
