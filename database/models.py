import aiosqlite
from database.db import DB_PATH

async def get_guild_setting(guild_id: int):
    """Mengambil setting guild dari database SQLite."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM guild_settings WHERE guild_id = ?", (guild_id,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return dict(row)
            return None

async def save_guild_setting(guild_id: int, **kwargs):
    """Menyimpan atau memperbarui setting guild di SQLite (UPSERT)."""
    current = await get_guild_setting(guild_id) or {
        "bound_channel_id": None,
        "is_247": 0,
        "loop_mode": "off",
        "volume": 1.0,
        "autoplay": 0
    }
    
    current.update(kwargs)
    
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO guild_settings (guild_id, bound_channel_id, is_247, loop_mode, volume, autoplay)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET
                bound_channel_id = excluded.bound_channel_id,
                is_247 = excluded.is_247,
                loop_mode = excluded.loop_mode,
                volume = excluded.volume,
                autoplay = excluded.autoplay
        """, (
            guild_id,
            current.get("bound_channel_id"),
            int(current.get("is_247", 0)),
            current.get("loop_mode", "off"),
            float(current.get("volume", 1.0)),
            int(current.get("autoplay", 0))
        ))
        await db.commit()

async def add_to_history(guild_id: int, title: str, url: str, author: str):
    """Menambahkan lagu ke tabel riwayat pemutaran guild."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            INSERT INTO play_history (guild_id, title, url, author)
            VALUES (?, ?, ?, ?)
        """, (guild_id, title, url, author))
        await db.commit()

async def get_history(guild_id: int, limit: int = 10):
    """Mengambil riwayat pemutaran lagu terakhir per guild."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT title, url, author, played_at FROM play_history
            WHERE guild_id = ?
            ORDER BY id DESC LIMIT ?
        """, (guild_id, limit)) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

async def delete_guild_data(guild_id: int):
    """Menghapus data guild saat bot di-kick / meninggalkan guild."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM guild_settings WHERE guild_id = ?", (guild_id,))
        await db.execute("DELETE FROM play_history WHERE guild_id = ?", (guild_id,))
        await db.commit()
