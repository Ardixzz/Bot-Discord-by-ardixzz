import discord
from discord.ext import commands
from core.music_queue import get_queue
from database.models import save_guild_setting
from ui.embeds import build_success_embed, build_error_embed, build_info_embed

class SettingsCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.hybrid_command(name="247", aliases=["24/7", "stay247"])
    @commands.has_permissions(manage_guild=True)
    async def toggle_247(self, ctx):
        """Toggle mode stay 24/7 Voice Channel per server (Admin)."""
        mq = get_queue(ctx.guild.id)
        mq.is_247 = not mq.is_247
        if mq.is_247 and ctx.author.voice and ctx.author.voice.channel:
            mq.bound_channel_id = ctx.author.voice.channel.id

        await mq.save_settings()
        status = "🟢 ON" if mq.is_247 else "🔴 OFF"
        await ctx.send(embed=build_success_embed(f"Mode 24/7 Voice Stay: `{status}`", "📻 Mode 24/7"))

    @commands.hybrid_command(name="setchannel")
    @commands.has_permissions(manage_guild=True)
    async def set_channel(self, ctx, channel: discord.VoiceChannel = None):
        """Mengatur Voice Channel 24/7 khusus untuk server ini (Admin)."""
        if not channel:
            if ctx.author.voice and ctx.author.voice.channel:
                channel = ctx.author.voice.channel
            else:
                await ctx.send(embed=build_error_embed("Harap sebutkan voice channel atau berada di Voice Channel tersebut!\n*Contoh:* `!setchannel #Voice 1`", "❌ Voice Channel Diperlukan"))
                return

        mq = get_queue(ctx.guild.id)
        mq.bound_channel_id = channel.id
        mq.is_247 = True
        await mq.save_settings()

        await ctx.send(embed=build_success_embed(f"Berhasil mendaftarkan Voice Channel 24/7 server ini ke: `{channel.name}`", "📌 Voice Channel 24/7 Registered"))

    @commands.hybrid_command(name="loop", aliases=["repeat"])
    async def loop_cmd(self, ctx, mode: str = None):
        """Mengatur mode perulangan lagu (off, track, queue)."""
        mq = get_queue(ctx.guild.id)
        valid_modes = ["off", "track", "queue"]

        if not mode:
            curr_idx = valid_modes.index(mq.loop_mode)
            mq.loop_mode = valid_modes[(curr_idx + 1) % len(valid_modes)]
        else:
            m = mode.lower()
            if m not in valid_modes:
                await ctx.send(embed=build_error_embed("Mode loop tidak valid! Pilihan: `off`, `track`, `queue`.", "❌ Mode Tidak Valid"))
                return
            mq.loop_mode = m

        await mq.save_settings()
        await ctx.send(embed=build_success_embed(f"Mode Loop diubah ke: `{mq.loop_mode.upper()}`", "🔁 Mode Loop"))

    @commands.hybrid_command(name="autoplay", aliases=["ap"])
    async def autoplay_cmd(self, ctx):
        """Toggle mode rekomendasi lagu otomatis saat antrean habis."""
        mq = get_queue(ctx.guild.id)
        mq.autoplay = not mq.autoplay
        await mq.save_settings()
        status = "🟢 ON" if mq.autoplay else "🔴 OFF"
        await ctx.send(embed=build_success_embed(f"Mode AutoPlay: `{status}`", "📻 Mode AutoPlay"))

    @commands.hybrid_command(name="volume", aliases=["vol"])
    async def volume_cmd(self, ctx, vol: int = None):
        """Mengatur volume pemutaran musik (1-150%)."""
        mq = get_queue(ctx.guild.id)
        if vol is None:
            await ctx.send(embed=build_info_embed(f"Volume pemutaran saat ini: `{int(mq.volume * 100)}%`", "🔊 Volume Control"))
            return

        if vol < 1 or vol > 150:
            await ctx.send(embed=build_error_embed("Volume harus di antara 1% sampai 150%!", "❌ Volume Tidak Valid"))
            return

        mq.volume = vol / 100.0
        await mq.save_settings()

        vc = ctx.guild.voice_client
        if vc and vc.source and hasattr(vc.source, 'volume'):
            vc.source.volume = mq.volume

        await ctx.send(embed=build_success_embed(f"Volume pemutaran diatur ke: `{vol}%`", "🔊 Volume Adjusted"))

async def setup(bot):
    await bot.add_cog(SettingsCommands(bot))
