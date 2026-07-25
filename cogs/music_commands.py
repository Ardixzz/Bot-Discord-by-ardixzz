import discord
from discord import app_commands
from discord.ext import commands
import asyncio
import time
import random
import urllib.parse
from config import FFMPEG_OPTIONS, COLOR_PRIMARY, RADIO_STATIONS
from core.music_queue import get_queue, MAX_QUEUE_SIZE, MusicQueue
from core.audio_resolver import get_audio_track, fetch_search_results
from core.spotify_parser import parse_spotify_url
from core.lyrics import fetch_lyrics
from core.autoplay_engine import fetch_autoplay_recommendation
from database.models import add_to_history, get_history
from ui.embeds import build_now_playing_embed, create_progress_bar, build_success_embed, build_error_embed, build_info_embed
from cogs.music_controls_view import MusicControlView, QueuePaginatorView, SearchSelectView, can_control_player

class MusicCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def play_next_song_async(self, ctx):
        """Memutar lagu berikutnya dalam antrean (Async Thread-Safe)."""
        mq = get_queue(ctx.guild.id)
        
        async with mq.lock:
            if mq.skip_loop:
                mq.skip_loop = False
            elif mq.loop_mode == "track" and mq.current and not mq.manual_stop:
                track_to_repeat = mq.current.copy()
                mq.queue.insert(0, track_to_repeat)
            elif mq.loop_mode == "queue" and mq.current and not mq.manual_stop:
                track_to_requeue = mq.current.copy()
                mq.queue.append(track_to_requeue)

            if mq.manual_stop:
                mq.manual_stop = False
                return

            if not mq.queue:
                if mq.autoplay and mq.last_played:
                    rec_track = await fetch_autoplay_recommendation(self.bot.session, mq)
                    if rec_track:
                        rec_track['requested_by'] = "📻 AutoPlay Mode"
                        rec_track['requested_by_id'] = None
                        rec_track['requested_by_icon'] = self.bot.user.display_avatar.url
                        mq.queue.append(rec_track)

            if not mq.queue:
                mq.is_playing = False
                mq.is_paused = False
                mq.current = None
                return

            next_track = mq.queue.pop(0)

        await self.prepare_track_and_play(ctx, next_track)

    async def prepare_track_and_play(self, ctx, track):
        """Mengeksekusi resolution audio MP3 dan memutar lagu via FFmpeg."""
        mq = get_queue(ctx.guild.id)

        if not track.get('audio_url'):
            resolved = await get_audio_track(self.bot.session, track['query'])
            if resolved:
                track.update(resolved)
            else:
                await ctx.send(f"⚠️ **Tidak dapat memutar lagu:** `{track['title']}`. Melompati ke lagu berikutnya...")
                await self.play_next_song_async(ctx)
                return

        async with mq.lock:
            mq.current = track
            mq.last_played = track
            mq.is_playing = True
            mq.is_paused = False
            mq.start_time = time.time()
            mq.pause_start_time = 0.0
            mq.total_paused_duration = 0.0
            mq.seek_offset = float(track.get('seek_offset', 0.0))
            mq.skip_votes.clear()
            mq.stop_votes.clear()

            if track.get('title'):
                mq.played_history.add(track['title'])
            if track.get('url'):
                mq.played_history.add(track['url'])
            if len(mq.played_history) > 100:
                mq.played_history = set(list(mq.played_history)[-50:])

        # Save to SQLite History
        await add_to_history(ctx.guild.id, track.get('title', 'Unknown'), track.get('url', ''), track.get('author', ''))

        voice_client = ctx.guild.voice_client
        if not voice_client or not voice_client.is_connected():
            mq.is_playing = False
            mq.is_paused = False
            return

        try:
            if voice_client.is_playing() or voice_client.is_paused():
                try:
                    voice_client.stop()
                except Exception:
                    pass

            ffmpeg_opts = FFMPEG_OPTIONS.copy()
            before_opts = ffmpeg_opts['before_options']

            if track.get('http_headers'):
                headers_str = "".join([f"{k}: {v}\r\n" for k, v in track['http_headers'].items()])
                before_opts += f' -headers "{headers_str}"'
            elif 'googlevideo.com' in track.get('audio_url', ''):
                before_opts += ' -headers "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36\r\n"'

            if track.get('seek_offset'):
                sec = int(track['seek_offset'])
                before_opts += f" -ss {sec}"
            ffmpeg_opts['before_options'] = before_opts

            raw_source = discord.FFmpegPCMAudio(track['audio_url'], **ffmpeg_opts)
            transformed_source = discord.PCMVolumeTransformer(raw_source, volume=mq.volume)

            def after_callback(error):
                if error:
                    print(f"[FFmpeg Playback Error]: {error}")
                asyncio.run_coroutine_threadsafe(self.play_next_song_async(ctx), self.bot.loop)

            voice_client.play(transformed_source, after=after_callback)

            # Memory Leak Protection: Stop and Disable Old Now Playing View
            if mq.last_now_playing_message and mq.last_now_playing_view:
                try:
                    mq.last_now_playing_view.stop()
                    for child in mq.last_now_playing_view.children:
                        child.disabled = True
                    await mq.last_now_playing_message.edit(view=mq.last_now_playing_view)
                except Exception:
                    pass

            embed = build_now_playing_embed(mq)
            new_view = MusicControlView(ctx)
            msg = await ctx.send(embed=embed, view=new_view)
            
            mq.last_now_playing_message = msg
            mq.last_now_playing_view = new_view

        except Exception as e:
            print(f"[Prepare Track Error]: {e}")
            await ctx.send(f"❌ **Error saat memutar lagu:** {e}")
            await self.play_next_song_async(ctx)

    @commands.hybrid_command(name="play", aliases=["p"])
    @commands.cooldown(1, 3, commands.BucketType.user)
    async def play(self, ctx, *, query: str = None):
        """Memutar lagu dari YouTube/Spotify (termasuk Playlist & Album)."""
        if not query:
            await ctx.send(embed=build_error_embed("Harap masukkan judul lagu atau link Spotify/YouTube!\n*Contoh:* `!p laskar pelangi`", "❌ Perintah Tidak Lengkap"))
            return

        if not ctx.author.voice or not ctx.author.voice.channel:
            await ctx.send(embed=build_error_embed("Anda harus berada di Voice Channel terlebih dahulu!", "❌ Voice Channel Diperlukan"))
            return

        target_channel = ctx.author.voice.channel
        voice_client = ctx.guild.voice_client

        if not voice_client or not voice_client.is_connected():
            try:
                voice_client = await target_channel.connect(reconnect=True, timeout=30.0, self_deaf=True)
            except Exception as e:
                await ctx.send(embed=build_error_embed(f"Gagal terhubung ke Voice Channel: {e}", "❌ Gagal Terhubung"))
                return
        elif voice_client.channel != target_channel:
            await voice_client.move_to(target_channel)

        mq = get_queue(ctx.guild.id, target_channel.id)

        if len(mq.queue) >= MAX_QUEUE_SIZE:
            await ctx.send(embed=build_error_embed(f"Antrean telah mencapai batas maksimal ({MAX_QUEUE_SIZE} lagu)!", "⚠️ Antrean Penuh"))
            return

        # Check Spotify URL
        if 'open.spotify.com' in query or 'spotify:' in query:
            msg_loading = await ctx.send(embed=build_info_embed("Mengekstrak metadata dari URL Spotify...", "🔎 Memproses URL Spotify"))
            try:
                spotify_res = await parse_spotify_url(self.bot.session, query)
                if not spotify_res or not spotify_res.get('tracks'):
                    await msg_loading.edit(embed=build_error_embed("Gagal mengekstrak metadata dari URL Spotify tersebut.", "❌ Spotify Error"))
                    return

                added_count = 0
                total_spotify_tracks = len(spotify_res['tracks'])
                is_playlist_or_album = spotify_res.get('type') != 'track'

                async with mq.lock:
                    for idx, t in enumerate(spotify_res['tracks'], start=1):
                        if len(mq.queue) >= MAX_QUEUE_SIZE:
                            break
                        mq.queue.append({
                            'title': t['title'],
                            'author': t['artists'],
                            'url': f"https://www.youtube.com/results?search_query={urllib.parse.quote(t['query'])}",
                            'duration': '-',
                            'query': t['query'],
                            'playlist_name': spotify_res['entity_title'] if is_playlist_or_album else None,
                            'playlist_index': idx if is_playlist_or_album else None,
                            'playlist_total': total_spotify_tracks if is_playlist_or_album else None,
                            'requested_by': ctx.author.display_name,
                            'requested_by_id': ctx.author.id,
                            'requested_by_icon': ctx.author.display_avatar.url
                        })
                        added_count += 1

                if spotify_res['type'] == 'track':
                    await msg_loading.edit(embed=build_success_embed(f"Menambahkan **[{spotify_res['tracks'][0]['title']}](https://open.spotify.com)** ke antrean.", "✅ Track Spotify Ditambahkan"))
                else:
                    await msg_loading.edit(embed=build_success_embed(f"Menambahkan **{added_count}** lagu dari Spotify {spotify_res['type'].capitalize()}:\n**{spotify_res['entity_title']}**", "📚 Spotify Playlist Ditambahkan"))

                if not mq.is_playing:
                    await self.play_next_song_async(ctx)
            except Exception as e:
                await msg_loading.edit(embed=build_error_embed(f"Terjadi kesalahan saat memproses URL Spotify: {e}", "❌ Error Spotify"))
            return

        # Regular YouTube / Keyword Search
        msg_search = await ctx.send(embed=build_info_embed(f"Mencari: `{query}` ...", "🔎 Mencari Lagu"))
        track_data = await get_audio_track(self.bot.session, query)
        if not track_data:
            await msg_search.edit(embed=build_error_embed(f"Lagu tidak ditemukan untuk query: `{query}`", "❌ Tidak Ditemukan"))
            return

        track_data['requested_by'] = ctx.author.display_name
        track_data['requested_by_id'] = ctx.author.id
        track_data['requested_by_icon'] = ctx.author.display_avatar.url

        async with mq.lock:
            mq.queue.append(track_data)
            q_len = len(mq.queue)

        if mq.is_playing:
            embed = discord.Embed(
                title="📋 Ditambahkan ke Antrean",
                description=f"**[{track_data['title']}]({track_data['url']})**",
                color=COLOR_PRIMARY
            )
            embed.add_field(name="⏱️ Durasi", value=f"`{track_data['duration']}`", inline=True)
            embed.add_field(name="📊 Posisi Antrean", value=f"`#{q_len}`", inline=True)
            embed.set_footer(text=f"Diminta oleh {ctx.author.display_name}", icon_url=ctx.author.display_avatar.url)
            await msg_search.edit(content=None, embed=embed)
        else:
            await msg_search.delete()
            await self.play_next_song_async(ctx)

    @play.autocomplete('query')
    async def play_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        if not current or len(current.strip()) < 2:
            return []

        if 'open.spotify.com' in current or 'http://' in current or 'https://' in current:
            return [app_commands.Choice(name=current[:100], value=current)]

        try:
            results = await fetch_search_results(self.bot.session, current.strip(), limit=5)
            choices = []
            for item in results:
                title = item.get('title') or item.get('query') or current
                if title:
                    dur = item.get('duration')
                    label = f"{title[:88]} [{dur}]" if (dur and dur != "-") else title[:100]
                    choices.append(app_commands.Choice(name=label[:100], value=title))
            return choices[:5]
        except Exception:
            return []

    @commands.hybrid_command(name="skip", aliases=["s", "next", "n"])
    @commands.cooldown(1, 2, commands.BucketType.user)
    async def skip(self, ctx):
        """Melompati lagu yang sedang diputar (Vote Skip jika bukan peminta/admin)."""
        mq = get_queue(ctx.guild.id)
        vc = ctx.guild.voice_client
        if not vc or not (vc.is_playing() or vc.is_paused()):
            await ctx.send(embed=build_error_embed("Tidak ada lagu yang sedang diputar saat ini.", "❌ Tidak Ada Lagu"))
            return

        is_bypass, required_votes = can_control_player(ctx.author, ctx.guild, mq)
        if is_bypass:
            mq.skip_loop = True
            vc.stop()
            await ctx.send(embed=build_success_embed("Melompati lagu ke trek berikutnya.", "⏭️ Skip Lagu"))
        else:
            mq.skip_votes.add(ctx.author.id)
            current_votes = len(mq.skip_votes)
            if current_votes >= required_votes:
                mq.skip_loop = True
                vc.stop()
                await ctx.send(embed=build_success_embed(f"Vote Skip Berhasil ({current_votes}/{required_votes})! Melompati lagu.", "🗳️ Vote Skip Berhasil"))
            else:
                remaining = required_votes - current_votes
                await ctx.send(embed=build_info_embed(f"Vote Skip: `{current_votes}/{required_votes}` (Diminta oleh {ctx.author.mention}). *Butuh {remaining} vote lagi!*", "🗳️ Vote Skip Progress"))

    @commands.hybrid_command(name="stop")
    async def stop(self, ctx):
        """Hentikan musik & bersihkan antrean."""
        mq = get_queue(ctx.guild.id)
        vc = ctx.guild.voice_client
        if not vc or not (vc.is_playing() or vc.is_paused()):
            await ctx.send(embed=build_error_embed("Tidak ada lagu yang sedang diputar saat ini.", "❌ Tidak Ada Lagu"))
            return

        is_bypass, required_votes = can_control_player(ctx.author, ctx.guild, mq)
        if is_bypass:
            async with mq.lock:
                mq.manual_stop = True
                mq.autoplay = False
                mq.loop_mode = "off"
                mq.queue.clear()
                mq.current = None
                mq.last_played = None
                mq.is_playing = False
                mq.is_paused = False
                mq.stop_votes.clear()
                vc.stop()
            await ctx.send(embed=build_success_embed("Pemutaran dihentikan & antrean dikosongkan.", "⏹️ Pemutaran Dihentikan"))
        else:
            mq.stop_votes.add(ctx.author.id)
            current_votes = len(mq.stop_votes)
            if current_votes >= required_votes:
                async with mq.lock:
                    mq.manual_stop = True
                    mq.autoplay = False
                    mq.loop_mode = "off"
                    mq.queue.clear()
                    mq.current = None
                    mq.last_played = None
                    mq.is_playing = False
                    mq.is_paused = False
                    mq.stop_votes.clear()
                    vc.stop()
                await ctx.send(embed=build_success_embed(f"Vote Stop Berhasil ({current_votes}/{required_votes})! Pemutaran dihentikan.", "⏹️ Pemutaran Dihentikan"))
            else:
                remaining = required_votes - current_votes
                await ctx.send(embed=build_info_embed(f"Vote Stop: `{current_votes}/{required_votes}` (Diminta oleh {ctx.author.mention}). *Butuh {remaining} vote lagi!*", "🗳️ Vote Stop Progress"))

    @commands.hybrid_command(name="pause")
    async def pause(self, ctx):
        """Jeda pemutaran musik."""
        mq = get_queue(ctx.guild.id)
        vc = ctx.guild.voice_client
        if not vc or not vc.is_playing():
            await ctx.send(embed=build_error_embed("Tidak ada lagu yang sedang diputar saat ini.", "❌ Tidak Ada Lagu"))
            return

        is_bypass, _ = can_control_player(ctx.author, ctx.guild, mq)
        if not is_bypass:
            await ctx.send(embed=build_error_embed("Hanya peminta lagu atau Admin yang dapat mempause lagu.", "🔒 Akses Ditolak"))
            return

        async with mq.lock:
            mq.is_paused = True
            mq.pause_start_time = time.time()
            vc.pause()
        await ctx.send(embed=build_success_embed("Memposting / Jeda pemutaran musik.", "⏸️ Musik Dijeda"))

    @commands.hybrid_command(name="resume")
    async def resume(self, ctx):
        """Lanjutkan pemutaran musik."""
        mq = get_queue(ctx.guild.id)
        vc = ctx.guild.voice_client
        if not vc or not vc.is_paused():
            await ctx.send(embed=build_error_embed("Pemutaran musik tidak sedang di-pause.", "❌ Tidak Di-pause"))
            return

        is_bypass, _ = can_control_player(ctx.author, ctx.guild, mq)
        if not is_bypass:
            await ctx.send(embed=build_error_embed("Hanya peminta lagu atau Admin yang dapat melanjutkannya.", "🔒 Akses Ditolak"))
            return

        async with mq.lock:
            mq.is_paused = False
            mq.total_paused_duration += (time.time() - mq.pause_start_time)
            mq.pause_start_time = 0.0
            vc.resume()
        await ctx.send(embed=build_success_embed("Melanjutkan pemutaran musik.", "▶️ Musik Dilanjutkan"))

    @commands.command(name="seek")
    async def seek(self, ctx, timestamp: str = None):
        """Melompat ke detik atau timestamp mm:ss tertentu."""
        if not timestamp:
            await ctx.send(embed=build_error_embed("Harap masukkan timestamp! (Contoh: `!seek 1:30` atau `!seek 90`).", "❌ Timestamp Diperlukan"))
            return

        mq = get_queue(ctx.guild.id)
        if not mq.current:
            await ctx.send(embed=build_error_embed("Tidak ada lagu yang sedang diputar.", "❌ Tidak Ada Lagu"))
            return

        target_sec = 0
        try:
            if ':' in timestamp:
                parts = list(map(int, timestamp.split(':')))
                if len(parts) == 2:
                    target_sec = parts[0] * 60 + parts[1]
                elif len(parts) == 3:
                    target_sec = parts[0] * 3600 + parts[1] * 60 + parts[2]
            else:
                target_sec = int(timestamp)
        except Exception:
            await ctx.send(embed=build_error_embed("Format timestamp tidak valid!", "❌ Format Salah"))
            return

        track = mq.current.copy()
        track['seek_offset'] = target_sec

        async with mq.lock:
            mq.skip_loop = True
            mq.queue.insert(0, track)
            ctx.guild.voice_client.stop()

        await ctx.send(embed=build_success_embed(f"Melompat ke timestamp: `{timestamp}`", "⏩ Seek Timestamp"))

    @commands.command(name="skipto")
    async def skipto(self, ctx, index: int = None):
        """Melompat langsung ke nomor urut lagu tertentu di antrean."""
        if index is None:
            await ctx.send(embed=build_error_embed("Harap masukkan nomor antrean lagu! (Contoh: `!skipto 3`)", "❌ Nomor Required"))
            return

        mq = get_queue(ctx.guild.id)
        if index < 1 or index > len(mq.queue):
            await ctx.send(embed=build_error_embed(f"Nomor antrean tidak valid (1 - {len(mq.queue)}).", "❌ Nomor Tidak Valid"))
            return

        async with mq.lock:
            mq.skip_loop = True
            mq.queue = mq.queue[index - 1:]
            ctx.guild.voice_client.stop()

        await ctx.send(embed=build_success_embed(f"Melompat langsung ke lagu nomor **#{index}**.", "⏮️ Jump To Track"))

    @commands.hybrid_command(name="queue", aliases=["q"])
    async def queue_cmd(self, ctx):
        """Tampilkan daftar antrean lagu saat ini."""
        mq = get_queue(ctx.guild.id)
        if not mq.current and not mq.queue:
            await ctx.send("📜 **Antrean lagu saat ini kosong.**")
            return

        view = QueuePaginatorView(ctx)
        embed = await view.get_queue_embed()
        await ctx.send(embed=embed, view=view)

    @commands.hybrid_command(name="nowplaying", aliases=["np"])
    async def nowplaying(self, ctx):
        """Tampilkan detail lagu yang sedang diputar saat ini."""
        mq = get_queue(ctx.guild.id)
        if not mq.current:
            await ctx.send("❌ **Tidak ada lagu yang sedang diputar saat ini.**")
            return

        embed = build_now_playing_embed(mq)
        view = MusicControlView(ctx)
        await ctx.send(embed=embed, view=view)

    @commands.command(name="search")
    async def search_cmd(self, ctx, *, query: str = None):
        """Mencari 5 pilihan lagu dan memilih via dropdown menu."""
        if not query:
            await ctx.send("❌ **Harap masukkan kata kunci pencarian!** (Contoh: `!search Sheila On 7`)")
            return

        msg = await ctx.send(f"🔎 **Mencari 5 pilihan lagu untuk:** `{query}` ...")
        results = await fetch_search_results(self.bot.session, query, limit=5)
        if not results:
            await msg.edit(content=f"❌ **Tidak ditemukan hasil pencarian untuk:** `{query}`")
            return

        view = SearchSelectView(results, ctx)
        view.message = await msg.edit(content="🎵 **Silakan pilih lagu dari menu di bawah ini (30 detik):**", view=view)

    @commands.command(name="radio")
    async def radio_cmd(self, ctx, station_key: str = "lofi"):
        """Memutar stasiun radio Live 24/7 (lofi, indonesia, chill)."""
        key = station_key.lower()
        if key not in RADIO_STATIONS:
            await ctx.send(f"❌ **Stasiun radio tidak valid!** Pilihan: `{', '.join(RADIO_STATIONS.keys())}`")
            return

        if not ctx.author.voice or not ctx.author.voice.channel:
            await ctx.send("❌ **Anda harus berada di Voice Channel terlebih dahulu!**")
            return

        radio_info = RADIO_STATIONS[key]
        track_data = {
            'title': radio_info['title'],
            'url': radio_info['url'],
            'audio_url': radio_info['url'],
            'author': radio_info['author'],
            'duration': radio_info['duration'],
            'thumbnail': radio_info['thumbnail'],
            'requested_by': ctx.author.display_name,
            'requested_by_id': ctx.author.id,
            'requested_by_icon': ctx.author.display_avatar.url
        }

        voice_client = ctx.guild.voice_client
        if not voice_client or not voice_client.is_connected():
            voice_client = await ctx.author.voice.channel.connect(reconnect=True, timeout=30.0, self_deaf=True)

        mq = get_queue(ctx.guild.id, ctx.author.voice.channel.id)
        async with mq.lock:
            mq.queue.clear()
            mq.queue.append(track_data)

        await self.play_next_song_async(ctx)
        await ctx.send(f"📻 **Memutar Radio Live 24/7:** `{radio_info['title']}`")

    @commands.command(name="lyrics", aliases=["l"])
    async def lyrics_cmd(self, ctx, *, query: str = None):
        """Mencari & menampilkan lirik lagu."""
        mq = get_queue(ctx.guild.id)
        if not query and mq.current:
            query = f"{mq.current.get('author', '')} {mq.current.get('title', '')}".strip()

        if not query:
            await ctx.send("❌ **Harap masukkan judul lagu yang ingin dicari liriknya!**")
            return

        msg = await ctx.send(f"📜 **Mencari lirik untuk:** `{query}` ...")
        result = await fetch_lyrics(self.bot.session, query)

        if not result or not result.get('lyrics'):
            await msg.edit(content=f"❌ **Lirik tidak ditemukan untuk:** `{query}`")
            return

        lyrics_text = result['lyrics']
        if len(lyrics_text) > 3900:
            lyrics_text = lyrics_text[:3890] + "\n\n*(Lirik dipotong)*"

        embed = discord.Embed(
            title=f"📜 Lirik Lagu: {result['trackName']}",
            description=lyrics_text,
            color=COLOR_PRIMARY
        )
        if result.get('artistName'):
            embed.set_author(name=result['artistName'])

        await msg.edit(content=None, embed=embed)

    @commands.command(name="clear")
    async def clear_queue(self, ctx):
        """Kosongkan seluruh daftar antrean lagu."""
        mq = get_queue(ctx.guild.id)
        async with mq.lock:
            count = len(mq.queue)
            mq.queue.clear()
        await ctx.send(embed=build_success_embed(f"Berhasil menghapus **{count}** lagu dari antrean.", "🗑️ Antrean Dibersihkan"))

    @commands.command(name="remove")
    async def remove_track(self, ctx, index: int = None):
        """Hapus lagu dari antrean berdasarkan nomor urut."""
        if index is None:
            await ctx.send(embed=build_error_embed("Masukkan nomor lagu yang ingin dihapus dari antrean! (Contoh: `!remove 2`)", "❌ Nomor Required"))
            return

        mq = get_queue(ctx.guild.id)
        if index < 1 or index > len(mq.queue):
            await ctx.send(embed=build_error_embed(f"Nomor lagu tidak valid! Pilih 1 sampai {len(mq.queue)}.", "❌ Nomor Tidak Valid"))
            return

        async with mq.lock:
            removed = mq.queue.pop(index - 1)
        await ctx.send(embed=build_success_embed(f"Dihapus dari antrean: **[{removed['title']}]({removed['url']})**", "🗑️ Lagu Dihapus"))

    @commands.command(name="shuffle")
    async def shuffle_queue(self, ctx):
        """Acak urutan lagu dalam antrean."""
        mq = get_queue(ctx.guild.id)
        if len(mq.queue) < 2:
            await ctx.send(embed=build_error_embed("Butuh minimal 2 lagu di antrean untuk melakukan shuffle.", "❌ Antrean Terlalu Sedikit"))
            return

        async with mq.lock:
            random.shuffle(mq.queue)
        await ctx.send(embed=build_success_embed("Antrean lagu berhasil diacak secara acak!", "🔀 Shuffle Antrean"))

    @commands.command(name="previous", aliases=["prev"])
    async def previous_cmd(self, ctx):
        """Memutar kembali lagu yang sebelumnya diputar."""
        history = await get_history(ctx.guild.id, limit=2)
        if len(history) < 2:
            await ctx.send(embed=build_error_embed("Tidak ada lagu sebelumnya di riwayat pemutaran.", "❌ Riwayat Kosong"))
            return

        prev_track = history[1]
        await ctx.send(embed=build_success_embed(f"Memutar kembali lagu sebelumnya: **{prev_track['title']}**", "⏮️ Lagu Sebelumnya"))
        await self.play(ctx, query=prev_track['title'])

    @commands.command(name="history")
    async def history_cmd(self, ctx):
        """Tampilkan 10 lagu terakhir yang diputar di server ini."""
        history = await get_history(ctx.guild.id, limit=10)
        if not history:
            await ctx.send("📜 **Belum ada riwayat lagu yang diputar di server ini.**")
            return

        embed = discord.Embed(
            title="📜 Riwayat 10 Lagu Terakhir Diputar",
            color=COLOR_PRIMARY
        )
        text = ""
        for i, item in enumerate(history, start=1):
            text += f"`{i}.` **[{item['title']}]({item['url']})** | `{item['author']}`\n"
        embed.description = text
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="join", aliases=["j"])
    async def join_cmd(self, ctx):
        """Menghubungkan bot ke Voice Channel pengguna."""
        if not ctx.author.voice or not ctx.author.voice.channel:
            await ctx.send(embed=build_error_embed("Anda harus berada di Voice Channel terlebih dahulu!", "❌ Voice Channel Diperlukan"))
            return

        target_channel = ctx.author.voice.channel
        voice_client = ctx.guild.voice_client

        if not voice_client or not voice_client.is_connected():
            await target_channel.connect(reconnect=True, timeout=30.0, self_deaf=True)
            await ctx.send(embed=build_success_embed(f"Berhasil terhubung ke Voice Channel: **{target_channel.name}**", "🔊 Voice Connected"))
        elif voice_client.channel != target_channel:
            await voice_client.move_to(target_channel)
            await ctx.send(embed=build_success_embed(f"Pindah ke Voice Channel: **{target_channel.name}**", "🔊 Voice Moved"))
        else:
            await ctx.send(embed=build_info_embed(f"Bot sudah berada di Voice Channel: **{target_channel.name}**", "🔊 Voice Connected"))

    @commands.hybrid_command(name="leave", aliases=["dc", "dis", "disconnect"])
    async def leave_cmd(self, ctx):
        """Mengeluarkan bot dari Voice Channel."""
        voice_client = ctx.guild.voice_client
        if not voice_client or not voice_client.is_connected():
            await ctx.send(embed=build_error_embed("Bot tidak sedang terhubung ke Voice Channel.", "❌ Tidak Terhubung"))
            return

        mq = get_queue(ctx.guild.id)
        async with mq.lock:
            mq.is_247 = False
            mq.queue.clear()
            mq.current = None
            mq.is_playing = False
            mq.is_paused = False

        await voice_client.disconnect(force=True)
        await ctx.send(embed=build_success_embed("Berhasil keluar dari Voice Channel.", "👋 Disconnected"))

async def setup(bot):
    await bot.add_cog(MusicCommands(bot))
