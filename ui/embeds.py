import discord
from config import COLOR_PRIMARY, COLOR_SUCCESS, COLOR_ERROR, COLOR_WARNING
from core.music_queue import MusicQueue, get_elapsed_seconds

def create_progress_bar(elapsed_sec: float, duration_str: str) -> str:
    """Menghasilkan Progress Bar Visual [━━🔘━━━━━━━━━━] 01:23 / 04:30."""
    elapsed_min = int(elapsed_sec // 60)
    elapsed_s = int(elapsed_sec % 60)
    elapsed_formatted = f"{elapsed_min:02d}:{elapsed_s:02d}"

    if duration_str == "LIVE":
        return "`[🔴 LIVE STREAM]` Radio 24/7"

    total_sec = 0
    if duration_str and duration_str != "-":
        try:
            parts = list(map(int, str(duration_str).split(':')))
            if len(parts) == 3:
                total_sec = parts[0] * 3600 + parts[1] * 60 + parts[2]
            elif len(parts) == 2:
                total_sec = parts[0] * 60 + parts[1]
            elif len(parts) == 1:
                total_sec = parts[0]
        except Exception:
            total_sec = 0

    if total_sec == 0:
        dur_display = duration_str if (duration_str and duration_str != "-") else "-"
        return f"`[🔘━━━━━━━━━━━━]` `{elapsed_formatted} / {dur_display}`"

    progress = min(1.0, max(0.0, elapsed_sec / total_sec))
    bar_length = 12
    filled = int(progress * bar_length)
    bar = "━" * filled + "🔘" + "━" * max(0, bar_length - filled)
    
    return f"`[{bar}]` `{elapsed_formatted} / {duration_str}`"

def build_now_playing_embed(mq: MusicQueue) -> discord.Embed:
    """Membuat Embed Now Playing standar yang bersih tanpa bar statis."""
    track = mq.current
    if not track:
        return discord.Embed(title="❌ Tidak Ada Lagu", description="Tidak ada lagu yang sedang diputar.", color=COLOR_ERROR)

    status_text = " (⏸️ PAUSED)" if mq.is_paused else ""

    embed = discord.Embed(
        title=f"🎶 Sedang Diputar{status_text}",
        description=f"**[{track['title']}]({track['url']})**",
        color=COLOR_PRIMARY
    )
    embed.add_field(name="👤 Artis / Channel", value=f"`{track['author']}`", inline=True)
    embed.add_field(name="🔊 Volume", value=f"`{int(mq.volume * 100)}%`", inline=True)
    embed.add_field(name="🔁 Loop Mode", value=f"`{mq.loop_mode.upper()}`", inline=True)

    dur = track.get('duration', '-')
    if dur == "LIVE":
        embed.add_field(name="📻 Mode", value="`LIVE STREAM 24/7`", inline=True)
    elif dur and dur != "-":
        embed.add_field(name="⏱️ Durasi", value=f"`{dur}`", inline=True)

    if track.get('playlist_name'):
        embed.add_field(name="📚 Playlist Spotify", value=f"`{track['playlist_name']}`", inline=True)
    if track.get('playlist_index') and track.get('playlist_total'):
        embed.add_field(name="📊 Urutan Playlist", value=f"`Lagu #{track['playlist_index']} dari {track['playlist_total']}`", inline=True)

    if track.get('thumbnail'):
        embed.set_thumbnail(url=track['thumbnail'])

    req_by = track.get('requested_by', 'Sistem')
    req_icon = track.get('requested_by_icon')
    if req_icon:
        embed.set_footer(text=f"Diminta oleh {req_by}", icon_url=req_icon)
    else:
        embed.set_footer(text=f"Diminta oleh {req_by}")

    return embed

def build_success_embed(description: str, title: str = "✅ Berhasil") -> discord.Embed:
    """Membuat Kenium-style Embed sukses."""
    return discord.Embed(
        title=title,
        description=description,
        color=COLOR_SUCCESS
    )

def build_error_embed(description: str, title: str = "❌ Gagal") -> discord.Embed:
    """Membuat Kenium-style Embed error."""
    return discord.Embed(
        title=title,
        description=description,
        color=COLOR_ERROR
    )

def build_info_embed(description: str, title: str = None) -> discord.Embed:
    """Membuat Kenium-style Embed informasi / loading."""
    embed = discord.Embed(
        description=description,
        color=COLOR_PRIMARY
    )
    if title:
        embed.title = title
    return embed
