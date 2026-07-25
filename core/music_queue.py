import asyncio
import time
from database.models import save_guild_setting

MAX_QUEUE_SIZE = 500

class MusicQueue:
    def __init__(self, guild_id: int):
        self.guild_id = guild_id
        self.queue = []
        self.current = None
        self.last_played = None
        self.is_playing = False
        self.is_paused = False
        self.is_247 = False
        self.loop_mode = "off"        # "off", "track", "queue"
        self.autoplay = False
        self.volume = 1.0
        self.bound_channel_id = None
        self.played_history = set()
        self.start_time = 0.0
        self.seek_offset = 0.0
        self.pause_start_time = 0.0
        self.total_paused_duration = 0.0
        self.skip_votes = set()
        self.stop_votes = set()
        self.manual_stop = False
        self.skip_loop = False
        
        # Memory Leak Fix: simpan reference message Now Playing terakhir
        self.last_now_playing_message = None
        self.last_now_playing_view = None

        # Thread & Coroutine Synchronization Locks per Guild
        self.lock = asyncio.Lock()
        self.voice_lock = asyncio.Lock()

    async def save_settings(self):
        """Menyimpan state setting guild ke SQLite secara async."""
        await save_guild_setting(
            self.guild_id,
            bound_channel_id=self.bound_channel_id,
            is_247=int(self.is_247),
            loop_mode=self.loop_mode,
            volume=self.volume,
            autoplay=int(self.autoplay)
        )

guild_queues = {}

def get_queue(guild_id: int, default_channel_id: int = None) -> MusicQueue:
    """Mengambil atau menginisialisasi objek MusicQueue per guild."""
    if guild_id not in guild_queues:
        mq = MusicQueue(guild_id)
        if default_channel_id:
            mq.bound_channel_id = default_channel_id
            mq.is_247 = True
        guild_queues[guild_id] = mq
    return guild_queues[guild_id]

def remove_guild_queue(guild_id: int):
    """Menghapus objek MusicQueue saat bot meninggalkan server."""
    if guild_id in guild_queues:
        del guild_queues[guild_id]

def get_elapsed_seconds(mq: MusicQueue) -> float:
    """Menghitung detik pemutaran aktif dengan akurat (memperhitungkan pause & seek)."""
    if not mq.start_time:
        return 0.0
    if mq.is_paused:
        return max(0.0, mq.pause_start_time - mq.start_time - mq.total_paused_duration + mq.seek_offset)
    return max(0.0, time.time() - mq.start_time - mq.total_paused_duration + mq.seek_offset)
