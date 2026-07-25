"""
Launcher Redirect for Discord Music Bot.
Runs main.py to start the refactored modular Cogs architecture.
"""
import asyncio
import main

if __name__ == '__main__':
    try:
        asyncio.run(main.main())
    except (KeyboardInterrupt, SystemExit):
        pass

