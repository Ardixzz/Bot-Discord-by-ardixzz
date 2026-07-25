import discord
import time
import random
import aiohttp
from config import COLOR_PRIMARY
from core.music_queue import get_queue, get_elapsed_seconds, MusicQueue
from ui.embeds import create_progress_bar
from core.lyrics import fetch_lyrics

def can_control_player(user: discord.Member, guild: discord.Guild, mq: MusicQueue):
    """
    Mengembalikan (is_bypass: bool, required_votes: int).
    is_bypass = True jika user adalah peminta lagu, admin, atau sendirian di VC.
    """
    if not mq.current:
        return True, 0

    perms = user.guild_permissions
    if perms.administrator or perms.manage_guild or perms.manage_channels:
        return True, 0

    req_id = mq.current.get('requested_by_id')
    if req_id and user.id == req_id:
        return True, 0

    vc = guild.voice_client
    if vc and vc.channel:
        non_bot_members = [m for m in vc.channel.members if not m.bot]
        if len(non_bot_members) <= 1:
            return True, 0
        required_votes = min(3, len(non_bot_members))
        return False, required_votes

    return True, 0

class MusicControlView(discord.ui.View):
    """Panel Kontrol Tombol Interaktif untuk Now Playing dengan Memory Leak Protection."""
    def __init__(self, ctx):
        super().__init__(timeout=10800) # 3 jam timeout agar otomatis dibersihkan GC jika tidak aktif
        self.ctx = ctx
        self.update_buttons()

    def update_buttons(self):
        # We fetch current guild queue state
        mq = get_queue(self.ctx.guild.id) if not self.ctx.bot.is_closed() else None
        if not mq:
            return

        if mq.is_paused:
            self.pause_button.label = "Resume"
            self.pause_button.emoji = "▶️"
            self.pause_button.style = discord.ButtonStyle.success
        else:
            self.pause_button.label = "Pause"
            self.pause_button.emoji = "⏸️"
            self.pause_button.style = discord.ButtonStyle.secondary

        loop_labels = {"off": "Loop: OFF", "track": "Loop: TRACK", "queue": "Loop: QUEUE"}
        loop_styles = {"off": discord.ButtonStyle.secondary, "track": discord.ButtonStyle.primary, "queue": discord.ButtonStyle.success}
        self.loop_button.label = loop_labels.get(mq.loop_mode, "Loop")
        self.loop_button.style = loop_styles.get(mq.loop_mode, discord.ButtonStyle.secondary)

        if mq.autoplay:
            self.autoplay_button.label = "AutoPlay: ON"
            self.autoplay_button.style = discord.ButtonStyle.success
        else:
            self.autoplay_button.label = "AutoPlay: OFF"
            self.autoplay_button.style = discord.ButtonStyle.secondary

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        user_vc = interaction.user.voice.channel if interaction.user.voice else None
        bot_vc = interaction.guild.voice_client.channel if interaction.guild.voice_client else None
        if not user_vc or user_vc != bot_vc:
            await interaction.response.send_message("❌ **Anda harus berada di Voice Channel yang sama dengan bot untuk menggunakan tombol ini!**", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Pause", emoji="⏸️", style=discord.ButtonStyle.secondary, row=0)
    async def pause_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        mq = get_queue(interaction.guild.id)
        async with mq.lock:
            vc = interaction.guild.voice_client
            if not vc or not (vc.is_playing() or vc.is_paused()):
                await interaction.response.send_message("❌ Tidak ada lagu yang sedang diputar.", ephemeral=True)
                return

            is_bypass, _ = can_control_player(interaction.user, interaction.guild, mq)
            if not is_bypass:
                await interaction.response.send_message(f"🔒 **Hanya peminta lagu (`{mq.current.get('requested_by')}`) atau Admin yang dapat mempause/resume lagu ini!**", ephemeral=True)
                return

            if mq.is_paused:
                mq.is_paused = False
                mq.total_paused_duration += (time.time() - mq.pause_start_time)
                mq.pause_start_time = 0.0
                vc.resume()
                await interaction.response.send_message("▶️ **Melanjutkan pemutaran lagu.**", ephemeral=True)
            else:
                mq.is_paused = True
                mq.pause_start_time = time.time()
                vc.pause()
                await interaction.response.send_message("⏸️ **Memposting/Jeda pemutaran lagu.**", ephemeral=True)
            
            self.update_buttons()
            try:
                await interaction.message.edit(view=self)
            except Exception:
                pass

    @discord.ui.button(label="Skip", emoji="⏭️", style=discord.ButtonStyle.secondary, row=0)
    async def skip_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        mq = get_queue(interaction.guild.id)
        vc = interaction.guild.voice_client
        if not vc or not (vc.is_playing() or vc.is_paused()):
            await interaction.response.send_message("❌ Tidak ada lagu yang sedang diputar.", ephemeral=True)
            return

        is_bypass, required_votes = can_control_player(interaction.user, interaction.guild, mq)
        if is_bypass:
            mq.skip_loop = True
            vc.stop()
            await interaction.response.send_message("⏭️ **Melompati lagu.**", ephemeral=True)
        else:
            mq.skip_votes.add(interaction.user.id)
            current_votes = len(mq.skip_votes)
            if current_votes >= required_votes:
                mq.skip_loop = True
                vc.stop()
                await interaction.response.send_message(f"🗳️ **Vote Skip Berhasil ({current_votes}/{required_votes})!** Melompati lagu.", ephemeral=False)
            else:
                remaining = required_votes - current_votes
                await interaction.response.send_message(f"🗳️ **Vote Skip:** `{current_votes}/{required_votes}` (Diminta oleh {interaction.user.mention}). *Butuh {remaining} vote lagi!*", ephemeral=False)

    @discord.ui.button(label="Stop", emoji="⏹️", style=discord.ButtonStyle.danger, row=0)
    async def stop_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        mq = get_queue(interaction.guild.id)
        vc = interaction.guild.voice_client
        if not vc or not (vc.is_playing() or vc.is_paused()):
            await interaction.response.send_message("❌ Tidak ada lagu yang sedang diputar.", ephemeral=True)
            return

        is_bypass, required_votes = can_control_player(interaction.user, interaction.guild, mq)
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

            for child in self.children:
                child.disabled = True
            await interaction.response.send_message("⏹️ **Pemutaran dihentikan & antrean dikosongkan.**", ephemeral=True)
            try:
                await interaction.message.edit(view=self)
            except Exception:
                pass
        else:
            mq.stop_votes.add(interaction.user.id)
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
                for child in self.children:
                    child.disabled = True
                await interaction.response.send_message(f"⏹️ **Vote Stop Berhasil ({current_votes}/{required_votes})!** Pemutaran dihentikan.", ephemeral=False)
                try:
                    await interaction.message.edit(view=self)
                except Exception:
                    pass
            else:
                remaining = required_votes - current_votes
                await interaction.response.send_message(f"🗳️ **Vote Stop:** `{current_votes}/{required_votes}` (Diminta oleh {interaction.user.mention}). *Butuh {remaining} vote lagi!*", ephemeral=False)

    @discord.ui.button(label="Shuffle", emoji="🔀", style=discord.ButtonStyle.secondary, row=0)
    async def shuffle_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        mq = get_queue(interaction.guild.id)
        if len(mq.queue) < 2:
            await interaction.response.send_message("❌ Butuh minimal 2 lagu di antrean untuk melakukan shuffle.", ephemeral=True)
            return

        is_bypass, _ = can_control_player(interaction.user, interaction.guild, mq)
        if not is_bypass:
            await interaction.response.send_message("🔒 Hanya peminta lagu atau Admin yang dapat mengacak antrean.", ephemeral=True)
            return

        async with mq.lock:
            random.shuffle(mq.queue)

        await interaction.response.send_message("🔀 **Antrean lagu berhasil diacak!**", ephemeral=True)

    @discord.ui.button(label="Loop: OFF", emoji="🔁", style=discord.ButtonStyle.secondary, row=1)
    async def loop_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        mq = get_queue(interaction.guild.id)
        is_bypass, _ = can_control_player(interaction.user, interaction.guild, mq)
        if not is_bypass:
            await interaction.response.send_message("🔒 Hanya peminta lagu atau Admin yang dapat mengubah mode loop.", ephemeral=True)
            return

        modes = ["off", "track", "queue"]
        curr_idx = modes.index(mq.loop_mode)
        mq.loop_mode = modes[(curr_idx + 1) % len(modes)]
        await mq.save_settings()

        self.update_buttons()
        await interaction.response.send_message(f"🔁 **Mode Loop diubah ke:** `{mq.loop_mode.upper()}`", ephemeral=True)
        try:
            await interaction.message.edit(view=self)
        except Exception:
            pass

    @discord.ui.button(label="AutoPlay: OFF", emoji="📻", style=discord.ButtonStyle.secondary, row=1)
    async def autoplay_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        mq = get_queue(interaction.guild.id)
        is_bypass, _ = can_control_player(interaction.user, interaction.guild, mq)
        if not is_bypass:
            await interaction.response.send_message("🔒 Hanya peminta lagu atau Admin yang dapat mengubah mode AutoPlay.", ephemeral=True)
            return

        mq.autoplay = not mq.autoplay
        await mq.save_settings()

        status = "🟢 ON" if mq.autoplay else "🔴 OFF"
        self.update_buttons()
        await interaction.response.send_message(f"📻 **Mode AutoPlay:** `{status}`", ephemeral=True)
        try:
            await interaction.message.edit(view=self)
        except Exception:
            pass

    @discord.ui.button(label="Lirik", emoji="📜", style=discord.ButtonStyle.secondary, row=1)
    async def lyrics_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        mq = get_queue(interaction.guild.id)
        if not mq.current:
            await interaction.response.send_message("❌ Tidak ada lagu yang sedang diputar.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        query = f"{mq.current.get('author', '')} {mq.current.get('title', '')}".strip()
        result = await fetch_lyrics(interaction.client.session, query)

        if not result or not result.get('lyrics'):
            await interaction.followup.send(f"❌ Lirik untuk `{mq.current['title']}` tidak ditemukan.", ephemeral=True)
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

        await interaction.followup.send(embed=embed, ephemeral=True)

class QueuePaginatorView(discord.ui.View):
    def __init__(self, ctx):
        super().__init__(timeout=60.0)
        self.ctx = ctx
        self.page = 0
        self.per_page = 10
        self.update_buttons()

    def update_buttons(self):
        mq = get_queue(self.ctx.guild.id) if not self.ctx.bot.is_closed() else None
        if not mq:
            return
        max_pages = max(1, (len(mq.queue) + self.per_page - 1) // self.per_page)
        self.prev_button.disabled = (self.page == 0)
        self.next_button.disabled = (self.page >= max_pages - 1)

    async def get_queue_embed(self):
        mq = get_queue(self.ctx.guild.id)
        embed = discord.Embed(
            title="🎶 Daftar Antrean Musik",
            color=COLOR_PRIMARY
        )

        if mq.current:
            status_text = " (⏸️ PAUSED)" if mq.is_paused else ""
            dur = mq.current.get('duration', '-')
            dur_str = f" | `{dur}`" if (dur and dur != "-") else ""
            list_info = ""
            if mq.current.get('playlist_name') and mq.current.get('playlist_index'):
                list_info = f"\n*📚 Playlist:* `{mq.current['playlist_name']}` (Lagu #{mq.current['playlist_index']} dari {mq.current['playlist_total']})"

            embed.add_field(
                name=f"▶️ Sedang Diputar{status_text}:",
                value=f"**[{mq.current['title']}]({mq.current['url']})**{dur_str}{list_info}\n*Oleh:* {mq.current['requested_by']}",
                inline=False
            )

        if mq.queue:
            start_idx = self.page * self.per_page
            end_idx = start_idx + self.per_page
            queue_text = ""
            for i, track in enumerate(mq.queue[start_idx:end_idx], start=start_idx + 1):
                ready_badge = "⚡ " if track.get('audio_url') else ""
                list_tag = ""
                if track.get('playlist_index') and track.get('playlist_total'):
                    list_tag = f" `(#{track['playlist_index']}/{track['playlist_total']})`"
                queue_text += f"`{i}.` {ready_badge}**[{track['title']}]({track['url']})**{list_tag} | `{track['duration']}`\n"

            max_pages = (len(mq.queue) + self.per_page - 1) // self.per_page
            embed.add_field(name="📋 Lagu Berikutnya:", value=queue_text, inline=False)
            embed.set_footer(text=f"Halaman {self.page + 1}/{max_pages} | Total: {len(mq.queue)} lagu | Vol: {int(mq.volume * 100)}% | Loop: {mq.loop_mode.upper()} | 24/7: {'ON' if mq.is_247 else 'OFF'}")
        else:
            embed.add_field(name="📋 Lagu Berikutnya:", value="*(Tidak ada lagu berikutnya)*", inline=False)

        return embed

    @discord.ui.button(label="Sebelumnya", emoji="◀️", style=discord.ButtonStyle.primary)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.page > 0:
            self.page -= 1
            self.update_buttons()
            embed = await self.get_queue_embed()
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Berikutnya", emoji="▶️", style=discord.ButtonStyle.primary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        mq = get_queue(self.ctx.guild.id)
        max_pages = (len(mq.queue) + self.per_page - 1) // self.per_page
        if self.page < max_pages - 1:
            self.page += 1
            self.update_buttons()
            embed = await self.get_queue_embed()
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Refresh", emoji="🔄", style=discord.ButtonStyle.secondary)
    async def refresh_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.update_buttons()
        embed = await self.get_queue_embed()
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Bersihkan", emoji="🗑️", style=discord.ButtonStyle.danger)
    async def clear_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        user_vc = interaction.user.voice.channel if interaction.user.voice else None
        bot_vc = interaction.guild.voice_client.channel if interaction.guild.voice_client else None
        if not user_vc or user_vc != bot_vc:
            await interaction.response.send_message("❌ Anda harus berada di Voice Channel yang sama untuk membersihkan antrean.", ephemeral=True)
            return

        mq = get_queue(self.ctx.guild.id)
        is_bypass, _ = can_control_player(interaction.user, interaction.guild, mq)
        if not is_bypass:
            await interaction.response.send_message("🔒 Hanya peminta lagu atau Admin yang dapat membersihkan antrean.", ephemeral=True)
            return

        async with mq.lock:
            count = len(mq.queue)
            mq.queue.clear()
        
        self.update_buttons()
        embed = await self.get_queue_embed()
        await interaction.response.send_message(f"🗑️ Berhasil menghapus {count} lagu dari antrean.", ephemeral=True)
        try:
            await interaction.message.edit(embed=embed, view=self)
        except Exception:
            pass

class SearchDropdown(discord.ui.Select):
    def __init__(self, results, ctx):
        options = []
        for i, res in enumerate(results[:5]):
            options.append(discord.SelectOption(
                label=f"{i+1}. {res['title']}"[:100],
                value=str(i),
                description=f"Durasi: {res['duration']}"[:100],
                emoji="🎵"
            ))
        super().__init__(placeholder="🎵 Pilih lagu yang ingin diputar...", min_values=1, max_values=1, options=options)
        self.results = results
        self.ctx = ctx

    async def callback(self, interaction: discord.Interaction):
        if interaction.user != self.ctx.author:
            await interaction.response.send_message("❌ Hanya pemanggil m!search yang dapat memilih dari menu ini.", ephemeral=True)
            return

        idx = int(self.values[0])
        selected_query = self.results[idx]['query']
        await interaction.response.send_message(f"✅ **Memilih:** `{self.results[idx]['title']}`", ephemeral=True)
        try:
            await self.view.message.delete()
        except Exception:
            pass

        # Trigger play command
        music_cog = self.ctx.bot.get_cog("MusicCommands")
        if music_cog:
            await music_cog.play(self.ctx, query=selected_query)

class SearchSelectView(discord.ui.View):
    def __init__(self, results, ctx):
        super().__init__(timeout=30.0)
        self.message = None
        self.add_item(SearchDropdown(results, ctx))

    async def on_timeout(self):
        if self.message:
            try:
                for child in self.children:
                    child.disabled = True
                await self.message.edit(content="⏰ **Waktu memilih telah habis.**", view=self)
            except Exception:
                pass
