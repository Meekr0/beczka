"""Shared mutable state for Beczka.

Both the Discord cog and the admin panel import this module directly,
ensuring they operate on the same queue and current track regardless of
how the cog is loaded by discord.py's extension system.
"""

queue = []
current_url = None
current_service = None
title_cache = {}  # url -> title, avoids re-fetching from YouTube on every panel refresh
