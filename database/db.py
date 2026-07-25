import aiosqlite
import os
import logging

DB_PATH = "bot_database.db"
logger = logging.getLogger(__name__)

async def init_db():
    """Menginisialisasi SQLite database dan membuat tabel yang diperlukan jika belum ada."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id INTEGER PRIMARY KEY,
                bound_channel_id INTEGER,
                is_247 INTEGER DEFAULT 0,
                loop_mode TEXT DEFAULT 'off',
                volume REAL DEFAULT 1.0,
                autoplay INTEGER DEFAULT 0,
                audio_filter TEXT DEFAULT 'none'
            )
        """)
        
        await db.execute("""
            CREATE TABLE IF NOT EXISTS play_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER,
                title TEXT,
                url TEXT,
                author TEXT,
                played_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.commit()
        logger.info("Database SQLite berhasil diinisialisasi.")
