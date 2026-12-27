"""Shared mutable state for Beczka.

Both the Discord cog and the admin panel import this module directly,
ensuring they operate on the same queue and current track regardless of
how the cog is loaded by discord.py's extension system.
"""

queue = []
current_url = None
current_service = None
voice_client = None  # set by musicCog, used by panel /api/skip
last_ctx = None      # last Discord ctx from !play, used by panel to trigger playback
title_cache = {}  # url -> title, avoids re-fetching from YouTube on every panel refresh


def reset_playback():
    """Clear the current track, queue, and voice client."""
    global current_url, current_service, voice_client
    queue.clear()
    current_url = None
    current_service = None
    voice_client = None
