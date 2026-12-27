import asyncio
import os
import re
from typing import List
from urllib.parse import parse_qs, urlparse

from pytubefix import YouTube, Playlist

from services.base_service import BaseService


def _download_audio_sync(url: str, output_path: str) -> bool:
    dir_path = os.path.dirname(output_path)
    file_name = os.path.basename(output_path)
    yt = YouTube(url)
    video = yt.streams.filter(only_audio=True).first()
    video.download(output_path=dir_path, filename=file_name)
    return True


def _get_title_sync(url: str) -> str:
    yt = YouTube(url)
    return yt.title


def _get_thumbnail_url(url: str) -> str | None:
    """Build a YouTube thumbnail URL locally, without a network request."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    is_youtube = host == "youtube.com" or host.endswith(".youtube.com")
    is_nocookie = host == "youtube-nocookie.com" or host.endswith(".youtube-nocookie.com")
    if host != "youtu.be" and not is_youtube and not is_nocookie:
        return None

    parts = parsed.path.strip("/").split("/")
    if host == "youtu.be":
        video_id = parts[0]
    elif len(parts) > 1 and parts[0] in {"embed", "shorts", "live"}:
        video_id = parts[1]
    else:
        video_id = parse_qs(parsed.query).get("v", [None])[0]

    if not video_id or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return None
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"


def _get_playlist_urls_sync(url: str) -> List[str]:
    playlist = Playlist(url)
    return list(playlist.video_urls)


def _get_playlist_title_sync(url: str) -> str:
    playlist = Playlist(url)
    return playlist.title


class YouTubeService(BaseService):
    """YouTube implementation of the music service.

    pytubefix is a synchronous library — all blocking calls are wrapped
    in asyncio.to_thread() to avoid blocking the event loop.
    """

    @staticmethod
    async def download_audio(url: str, output_path: str) -> bool:
        """Download audio from YouTube URL to the specified path."""
        try:
            return await asyncio.to_thread(_download_audio_sync, url, output_path)
        except Exception as e:
            print(f'Error: {str(e)}')
            return False

    @staticmethod
    async def get_title(url: str) -> str:
        """Get the title of the YouTube video."""
        try:
            return await asyncio.to_thread(_get_title_sync, url)
        except Exception as e:
            print(f'Error: {str(e)}')
            return "Something went wrong"

    @staticmethod
    def get_thumbnail_url(url: str) -> str | None:
        """Get the thumbnail URL without contacting YouTube."""
        return _get_thumbnail_url(url)

    @staticmethod
    async def is_playlist(url: str) -> bool:
        """Check if the URL is a YouTube playlist."""
        return "playlist" in url.lower() or "list=" in url.lower()

    @staticmethod
    async def get_playlist_urls(url: str) -> List[str]:
        """Get all video URLs from a YouTube playlist."""
        try:
            return await asyncio.to_thread(_get_playlist_urls_sync, url)
        except Exception as e:
            print(f'Error getting playlist: {str(e)}')
            return []

    @staticmethod
    async def get_playlist_title(url: str) -> str:
        """Get the title of a YouTube playlist."""
        try:
            return await asyncio.to_thread(_get_playlist_title_sync, url)
        except Exception as e:
            print(f'Error getting playlist title: {str(e)}')
            return "Playlist"
