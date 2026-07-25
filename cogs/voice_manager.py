import discord
from discord.ext import commands, tasks
import asyncio
import logging
from config import CLR_YELLOW, CLR_GREEN, CLR_RED, CLR_RESET, DEFAULT_VOICE_CHANNEL_ID
from core.music_queue import get_queue, MusicQueue

logger = logging.getLogger(__name__)

async def ensure_voice_connected(guild: discord.Guild, mq: MusicQueue):
    """
    Fungsi terpusat yang dilindungi asyncio.Lock per guild untuk menjamin
    koneksi 24/7 tetap aktif tanpa pernah terjadi race condition / double-connect.
    """
    if mq.voice_lock.locked():
        return

    async with mq.voice_lock:
        if not mq.is_247:
            return

        target_id = mq.bound_channel_id or DEFAULT_VOICE_CHANNEL_ID
        if not target_id:
            return

        channel = guild.get_channel(target_id)
        if not channel:
            return

        vc = guild.voice_client
        if not vc or not vc.is_connected():
            print(f"{CLR_YELLOW} 🔄 [VOICE MANAGER]{CLR_RESET} Connecting to 24/7 Voice Channel di {guild.name}: {channel.name}")
            try:
                if vc and not vc.is_connected():
                    try:
                        await vc.disconnect(force=True)
                    except Exception:
                        pass
                
                await channel.connect(reconnect=True, timeout=30.0, self_deaf=True)
                print(f"{CLR_GREEN} ✔ [VOICE MANAGER]{CLR_RESET} Berhasil terhubung di {guild.name}: {channel.name}")
            except Exception as e:
                print(f"{CLR_RED} ❌ [VOICE MANAGER ERROR]{CLR_RESET} Gagal di {guild.name}: {e}")

class VoiceManager(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.check_voice_connection.start()

    def cog_unload(self):
        self.check_voice_connection.cancel()

    @tasks.loop(seconds=30)
    async def check_voice_connection(self):
        """Task otomatis per 30 detik untuk memastikan bot tetap terhubung di Voice Channel 24/7."""
        if self.bot.is_closed():
            return

        for guild in self.bot.guilds:
            mq = get_queue(guild.id)
            if mq.is_247:
                await ensure_voice_connected(guild, mq)

    @check_voice_connection.before_loop
    async def before_check(self):
        await self.bot.wait_until_ready()

async def setup(bot):
    await bot.add_cog(VoiceManager(bot))
