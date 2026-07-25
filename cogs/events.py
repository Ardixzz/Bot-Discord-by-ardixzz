import discord
from discord.ext import commands
import sys
import logging
from config import print_banner, CLR_GREEN, CLR_BOLD, CLR_GRAY, CLR_RED, CLR_RESET, COLOR_ERROR, COLOR_WARNING
from core.music_queue import get_queue, remove_guild_queue
from database.models import get_guild_setting, delete_guild_data
from cogs.voice_manager import ensure_voice_connected
from ui.embeds import build_error_embed, build_info_embed

logger = logging.getLogger(__name__)

class EventHandlers(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        print_banner()
        server_count = len(self.bot.guilds)
        print(f"{CLR_GREEN} ✔ [ONLINE]{CLR_RESET} Logged in as   : {CLR_BOLD}{self.bot.user}{CLR_RESET} (ID: {self.bot.user.id})")
        print(f"{CLR_GREEN} ✔ [ONLINE]{CLR_RESET} Connected Guilds: {CLR_BOLD}{server_count} server(s){CLR_RESET}")
        print(f"{CLR_GRAY} ─────────────────────────────────────────────────────────────{CLR_RESET}\n")

        # Restore Guild Settings from SQLite
        for guild in self.bot.guilds:
            setting = await get_guild_setting(guild.id)
            if setting:
                mq = get_queue(guild.id)
                mq.bound_channel_id = setting.get("bound_channel_id")
                mq.is_247 = bool(setting.get("is_247", 0))
                mq.loop_mode = setting.get("loop_mode", "off")
                mq.volume = float(setting.get("volume", 1.0))
                mq.autoplay = bool(setting.get("autoplay", 0))

        activity = discord.Activity(
            type=discord.ActivityType.listening,
            name=f"!help | {server_count} server"
        )
        await self.bot.change_presence(activity=activity)

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        server_count = len(self.bot.guilds)
        activity = discord.Activity(
            type=discord.ActivityType.listening,
            name=f"!help | {server_count} server"
        )
        await self.bot.change_presence(activity=activity)

    @commands.Cog.listener()
    async def on_guild_remove(self, guild):
        server_count = len(self.bot.guilds)
        activity = discord.Activity(
            type=discord.ActivityType.listening,
            name=f"!help | {server_count} server"
        )
        await self.bot.change_presence(activity=activity)
        
        # Cleanup guild state
        remove_guild_queue(guild.id)
        await delete_guild_data(guild.id)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        if member.id == self.bot.user.id and before.channel is not None and after.channel is None:
            if self.bot.is_closed():
                return
            guild = before.channel.guild
            mq = get_queue(guild.id)
            if mq.is_247 and not self.bot.is_closed():
                await ensure_voice_connected(guild, mq)

    @commands.Cog.listener()
    async def on_command_error(self, ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return

        if isinstance(error, commands.CommandOnCooldown):
            embed = discord.Embed(
                title="⏳ Command Cooldown",
                description=f"Harap tunggu `{error.retry_after:.1f} detik` lagi sebelum menggunakan perintah ini.",
                color=COLOR_WARNING
            )
            await ctx.send(embed=embed)
            return

        if isinstance(error, commands.MissingPermissions):
            embed = discord.Embed(
                title="🔒 Akses Ditolak",
                description="Anda tidak memiliki izin yang cukup (Administrator / Manage Guild) untuk menggunakan perintah ini.",
                color=COLOR_ERROR
            )
            await ctx.send(embed=embed)
            return

        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(embed=build_error_embed("Argumen perintah tidak lengkap. Gunakan `!help` untuk bantuan.", "⚠️ Argumen Kurang"))
            return

        if isinstance(error, commands.BadArgument):
            await ctx.send(embed=build_error_embed("Argumen perintah tidak valid. Harap periksa kembali input Anda.", "⚠️ Argumen Tidak Valid"))
            return

        if isinstance(error, discord.errors.Forbidden):
            await ctx.send(embed=build_error_embed("Bot kurang permission! Harap berikan izin yang cukup ke bot di server ini.", "❌ Permission Ditolak"))
            return

        logger.error(f"[Command Error in {ctx.command}]: {error}")

async def setup(bot):
    await bot.add_cog(EventHandlers(bot))
