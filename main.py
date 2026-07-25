import discord
from discord.ext import commands
import asyncio
import aiohttp
import os
import sys
import logging
from logging.handlers import RotatingFileHandler
from config import DISCORD_TOKEN, CLR_RED, CLR_RESET
from database.db import init_db

# Make sure logs directory exists
os.makedirs("logs", exist_ok=True)

# Configure RotatingFileHandler and Console Logging
log_formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
file_handler = RotatingFileHandler("logs/bot.log", maxBytes=5*1024*1024, backupCount=3, encoding="utf-8")
file_handler.setFormatter(log_formatter)

console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))

logging.basicConfig(
    level=logging.INFO,
    handlers=[file_handler, console_handler]
)

# Quiet noisy discord internal loggers
logging.getLogger('discord').setLevel(logging.WARNING)
logging.getLogger('discord.gateway').setLevel(logging.WARNING)
logging.getLogger('discord.voice_state').setLevel(logging.WARNING)

intents = discord.Intents.default()
intents.message_content = True
intents.reactions = True

bot = commands.Bot(command_prefix=["m!", "M!", "!"], intents=intents, help_command=None)

@bot.event
async def setup_hook():
    # Initialize SQLite Database
    await init_db()
    
    # Initialize Global reusable aiohttp ClientSession
    bot.session = aiohttp.ClientSession()

    # Load All Cogs
    initial_extensions = [
        "cogs.voice_manager",
        "cogs.music_commands",
        "cogs.settings_commands",
        "cogs.utility_commands",
        "cogs.events"
    ]

    for ext in initial_extensions:
        try:
            await bot.load_extension(ext)
            logging.info(f"Cog '{ext}' berhasil dimuat.")
        except Exception as e:
            logging.error(f"Gagal memuat Cog '{ext}': {e}")

    # Sync Hybrid Commands with Discord
    try:
        synced = await bot.tree.sync()
        logging.info(f"Synced {len(synced)} slash command(s).")
    except Exception as e:
        logging.error(f"Gagal sync slash command: {e}")

async def main():
    async with bot:
        try:
            await bot.start(DISCORD_TOKEN)
        finally:
            if hasattr(bot, 'session') and bot.session and not bot.session.closed:
                await bot.session.close()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        print(f"\n{CLR_RED} 🛑 [SHUTDOWN]{CLR_RESET} Bot dihentikan secara bersih. Goodbye!\n")
