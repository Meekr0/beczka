import asyncio
import discord
import random
from discord.ext import commands

import state
from services.service_detector import detect_service, get_supported_services_list, get_service_instance

AUDIO_FILE_PATH = './data/audio/audio.webm'


async def playNext(ctx, vc):
    if state.voice_client is not vc or not vc.is_connected():
        return

    if state.queue:
        state.current_url = state.queue.pop(0)
        service = get_service_instance(detect_service(state.current_url))

        title = await service.get_title(state.current_url)
        if title is not None:
            state.title_cache[state.current_url] = title
        isAudioDownloaded = await service.download_audio(state.current_url, AUDIO_FILE_PATH)
        if state.voice_client is not vc or not vc.is_connected():
            return

        if isAudioDownloaded:
            await ctx.send(f'Now playing: {title or state.current_url}')
            if state.voice_client is not vc or not vc.is_connected():
                return
            state.voice_client = vc
            vc.play(discord.FFmpegPCMAudio(AUDIO_FILE_PATH), after=lambda e: asyncio.run_coroutine_threadsafe(playNext(ctx, vc), vc.loop))
        else:
            await ctx.send("Couldn't download the file")
            if state.queue:
                await playNext(ctx, vc)
            else:
                state.reset_playback()
                await ctx.send("Queue is empty, leaving the channel...")
                await vc.disconnect()
    else:
        state.reset_playback()
        await ctx.send("Queue is empty, leaving the channel...")
        await vc.disconnect()


class MusicCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_ready(self):
        print("MusicCog Ready")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        # Detect when the bot itself is disconnected from a voice channel
        if member == self.bot.user and before.channel is not None and after.channel is None:
            state.reset_playback()

    @commands.command()
    async def play(self, ctx, *, url: str):
        state.last_ctx = ctx

        # Detect service from URL
        detected_service = detect_service(url)

        if detected_service is None:
            await ctx.send(f"Unsupported URL. Supported services: {get_supported_services_list()}")
            return

        service = get_service_instance(detected_service)

        # Check if user is in a voice channel
        if ctx.author.voice is None or ctx.author.voice.channel is None:
            await ctx.send("Join a voice channel first.")
            return

        # Connect to voice channel
        vc = ctx.author.voice.channel
        currentChannel = ctx.voice_client
        if currentChannel is None:
            vc = await vc.connect()
        else:
            vc = currentChannel
        state.voice_client = vc

        # Check if URL is a playlist
        is_playlist = await service.is_playlist(url)

        if is_playlist:
            # Get all video URLs from the playlist
            playlist_urls = await service.get_playlist_urls(url)
            playlist_title = await service.get_playlist_title(url)

            if not playlist_urls:
                await ctx.send("Couldn't fetch playlist videos.")
                return

            # Filter out unsupported URLs from playlist
            valid_urls = [u for u in playlist_urls if detect_service(u) is not None]

            if not valid_urls:
                await ctx.send("No supported URLs found in playlist.")
                return

            # Add only valid URLs to queue
            state.queue.extend(valid_urls)

            if vc.is_playing():
                await ctx.send(f'Playlist "{playlist_title}" added to queue ({len(playlist_urls)} tracks)')
            else:
                await ctx.send(f'Now playing playlist "{playlist_title}" ({len(playlist_urls)} tracks)')
                await playNext(ctx, vc)
        else:
            # Single video
            state.queue.append(url)
            title = await service.get_title(url)
            if title is not None:
                state.title_cache[url] = title

            if vc.is_playing():
                await ctx.send(f'{title or url} added to queue')
            else:
                await playNext(ctx, vc)

    @commands.command()
    async def join(self, ctx):
        state.last_ctx = ctx

        if ctx.author.voice is None or ctx.author.voice.channel is None:
            await ctx.send("Join a voice channel first.")
            return

        if ctx.voice_client is not None:
            await ctx.send("I'm already in a voice channel.")
            return

        vc = await ctx.author.voice.channel.connect()
        state.voice_client = vc
        await ctx.send(f"Joined '{vc.channel.name}' — ready. Add tracks via panel or !play.")

    @commands.command()
    async def leave(self, ctx):
        vc = ctx.voice_client
        if vc is not None:
            state.reset_playback()
            await vc.disconnect()
            await ctx.send("Leaving the voice channel.")
        else:
            await ctx.send("I'm not in a voice channel.")

    @commands.command()
    async def queue(self, ctx):
        if state.queue:
            msg = await self.generateQueue(limit=5)
            await ctx.send(msg)
        else:
            await ctx.send("The queue is empty")

    @commands.command()
    async def clear(self, ctx):
        state.queue.clear()
        await ctx.send("Clearing queue...")

    @commands.command()
    async def shuffle(self, ctx):
        if state.queue:
            random.shuffle(state.queue)
            msg = "Queue shuffled.\n"
            msg += await self.generateQueue(limit=5)
            await ctx.send(msg)
        else:
            await ctx.send("Queue is empty, nothing to shuffle")

    @commands.command()
    async def skip(self, ctx):

        vc = ctx.voice_client
        if vc is not None and vc.is_playing():
            vc.stop()
            await ctx.send("Skipped current track.")
        else:
            await ctx.send("Nothing to skip")

    @commands.command()
    async def remove(self, ctx, index: int):
        if index < 1 or index > len(state.queue):
            await ctx.send(f"Invalid index. Queue has {len(state.queue)} tracks.")
            return
        url = state.queue.pop(index - 1)
        title = state.title_cache.get(url, url)
        await ctx.send(f"Removed: {title}")

    @commands.command()
    async def move(self, ctx, from_index: int, to_index: int):
        if not state.queue:
            await ctx.send("Queue is empty.")
            return
        if from_index < 1 or from_index > len(state.queue):
            await ctx.send(f"Invalid from_index. Queue has {len(state.queue)} tracks.")
            return
        if to_index < 1 or to_index > len(state.queue):
            await ctx.send(f"Invalid to_index. Queue has {len(state.queue)} tracks.")
            return
        if from_index == to_index:
            await ctx.send("Source and destination are the same.")
            return
        url = state.queue.pop(from_index - 1)
        state.queue.insert(to_index - 1, url)
        title = state.title_cache.get(url, url)
        await ctx.send(f"Moved '{title}' from position {from_index} to {to_index}.")

    @commands.command()
    async def help(self, ctx, page: int = 1):
        """Show available commands. Usage: !help [page]"""
        commands_list = [
            ("!play <url>", "Play a track or playlist from YouTube"),
            ("!join", "Join your voice channel"),
            ("!leave", "Leave the voice channel"),
            ("!queue", "Show current queue (max 5 tracks)"),
            ("!skip", "Skip currently playing track"),
            ("!clear", "Clear the entire queue"),
            ("!shuffle", "Randomly shuffle the queue"),
            ("!remove <index>", "Remove a track from queue by position"),
            ("!move <from> <to>", "Move a track to a different position"),
            ("!panel", "Open a temporary tunnel to the admin panel"),
            ("!panelstop", "Close the admin panel tunnel"),
            ("!help [page]", "Show this help message"),
        ]

        per_page = 6
        total_pages = (len(commands_list) + per_page - 1) // per_page

        if page < 1 or page > total_pages:
            await ctx.send(f"Invalid page. Use !help 1-{total_pages}")
            return

        start = (page - 1) * per_page
        end = start + per_page
        page_commands = commands_list[start:end]

        embed = discord.Embed(
            title=f"Beczka Commands (Page {page}/{total_pages})",
            color=discord.Color.blue()
        )

        for cmd, desc in page_commands:
            embed.add_field(name=cmd, value=desc, inline=False)

        if total_pages > 1:
            embed.set_footer(text=f"Use !help {page + 1} for next page" if page < total_pages else "Use !help 1 for first page")

        await ctx.send(embed=embed)

    async def generateQueue(self, limit=None):
        msg = ""
        for i, url in enumerate(state.queue[:limit] if limit else state.queue):
            # Skip playlist URLs in queue (they should have been expanded already)
            service = get_service_instance(detect_service(url))
            if await service.is_playlist(url):
                continue
            if url in state.title_cache:
                title = state.title_cache[url]
            else:
                title = await service.get_title(url)
                if title is not None:
                    state.title_cache[url] = title
                else:
                    title = url
            msg += f"{i + 1}. {title}\n"
        if limit and len(state.queue) > limit:
            msg += f"...and {len(state.queue) - limit} more tracks in queue."
        return msg


async def setup(bot):
    await bot.add_cog(MusicCog(bot))
