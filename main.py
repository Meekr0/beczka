import asyncio
import os

import discord
import uvicorn
from discord.ext import commands

from dotenv import load_dotenv

load_dotenv()

# Load configuration from environment variables
BOT_TOKEN = os.getenv('DISCORD_TOKEN')
PREFIXES = os.getenv('DISCORD_PREFIX', '!').split(',') if ',' in os.getenv('DISCORD_PREFIX', '!') else [os.getenv('DISCORD_PREFIX', '!')]
PANEL_PORT = int(os.getenv('PANEL_PORT', '6769'))
PANEL_HOST = os.getenv('PANEL_HOST', '127.0.0.1')
PANEL_TUNNEL_ENABLED = os.getenv('PANEL_TUNNEL_ENABLED', 'true').strip().lower() in ('1', 'true', 'yes', 'on')

intents = discord.Intents.default()
intents.message_content = True
intents.all()

# Prefixes to be used by the bot
def custom_prefixes(bot_name, msg):
    prefixes = PREFIXES
    return commands.when_mentioned_or(*prefixes)(bot_name, msg)


bot = commands.Bot(command_prefix=custom_prefixes, intents=intents, help_command=None)

# Load cogs when the bot is ready
@bot.event
async def on_ready():
    await bot.load_extension("cogs.musicCog")
    if PANEL_TUNNEL_ENABLED:
        await bot.load_extension("cogs.panelTunnelCog")
    print("Ready!")


async def main():
    config = uvicorn.Config(
        "panel.app:app",
        host=PANEL_HOST,
        port=PANEL_PORT,
        log_level="info",
    )
    server = uvicorn.Server(config)
    await asyncio.gather(
        bot.start(BOT_TOKEN),
        server.serve(),
    )


if __name__ == "__main__":
    asyncio.run(main())
