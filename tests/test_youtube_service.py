import asyncio
import os
import shutil
import subprocess
import urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch, MagicMock

import pytest

from services.youtube import youtube_service


YOUTUBE_TEST_URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
EXPECTED_DURATION_IN_SECONDS = 213


def test_download_audio_saves_stream(monkeypatch, tmp_path):
    audio_bytes = b"test audio data"
    audio_stream = Mock()
    audio_stream.download.side_effect = lambda output_path, filename: Path(output_path, filename).write_bytes(audio_bytes)
    streams = Mock()
    streams.filter.return_value = streams
    streams.first.return_value = audio_stream

    monkeypatch.setattr(
        youtube_service, "YouTube", lambda url: SimpleNamespace(streams=streams)
    )

    output_file = f"{tmp_path}{os.sep}audio.webm"
    assert asyncio.run(youtube_service.YouTubeService.download_audio("https://example.com/video", output_file))
    assert Path(output_file).read_bytes() == audio_bytes


def test_download_audio_from_youtube(monkeypatch, tmp_path):
    url = YOUTUBE_TEST_URL
    if not url:
        pytest.skip("Set YOUTUBE_TEST_URL to run the YouTube integration test")

    ffprobe = shutil.which("ffprobe")
    assert ffprobe, "ffprobe is required for the YouTube integration test (install FFmpeg)"

    output_file = f"{tmp_path}{os.sep}audio.webm"
    audio_path = Path(output_file)

    assert asyncio.run(youtube_service.YouTubeService.download_audio(url, output_file))
    assert audio_path.is_file()
    minimum_size = int(os.getenv("YOUTUBE_TEST_MIN_SIZE_BYTES", "1024"))
    assert audio_path.stat().st_size >= minimum_size

    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(audio_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    duration = float(result.stdout.strip())
    assert duration > 0
    
    expected_duration = EXPECTED_DURATION_IN_SECONDS
    if expected_duration:
        assert duration == pytest.approx(float(expected_duration), abs=2.0)


# Playlist tests

@pytest.mark.asyncio
async def test_is_playlist():
    """Test playlist URL detection."""
    # Test various playlist URL formats
    assert await youtube_service.YouTubeService.is_playlist("https://www.youtube.com/playlist?list=PL123") == True
    assert await youtube_service.YouTubeService.is_playlist("https://youtube.com/playlist?list=PL456") == True
    assert await youtube_service.YouTubeService.is_playlist("https://www.youtube.com/watch?v=ABC&list=PL789") == True
    
    # Test non-playlist URLs
    assert await youtube_service.YouTubeService.is_playlist("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == False
    assert await youtube_service.YouTubeService.is_playlist("https://youtube.com/watch?v=ABC123") == False


@pytest.mark.asyncio
async def test_get_playlist_urls():
    """Test getting video URLs from a playlist."""
    test_url = "https://www.youtube.com/playlist?list=PL123"
    test_video_urls = [
        "https://www.youtube.com/watch?v=video1",
        "https://www.youtube.com/watch?v=video2",
        "https://www.youtube.com/watch?v=video3"
    ]
    
    # Mock the Playlist class
    mock_playlist = MagicMock()
    mock_playlist.video_urls = test_video_urls
    
    with patch('services.youtube.youtube_service.Playlist', return_value=mock_playlist):
        result = await youtube_service.YouTubeService.get_playlist_urls(test_url)
        assert result == test_video_urls


@pytest.mark.asyncio
async def test_get_playlist_title():
    """Test getting playlist title."""
    test_url = "https://www.youtube.com/playlist?list=PL123"
    test_title = "Test Playlist"
    
    # Mock the Playlist class
    mock_playlist = MagicMock()
    mock_playlist.title = test_title
    
    with patch('services.youtube.youtube_service.Playlist', return_value=mock_playlist):
        result = await youtube_service.YouTubeService.get_playlist_title(test_url)
        assert result == test_title


@pytest.mark.asyncio
async def test_get_title_returns_none_on_persistent_403(monkeypatch):
    """Persistent 403: retried 3 times, then None. No fallback string."""
    calls = []

    def failing_youtube(url):
        calls.append(url)
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)

    async def no_sleep(*args, **kwargs):
        pass

    monkeypatch.setattr(youtube_service, "YouTube", failing_youtube)
    monkeypatch.setattr(asyncio, "sleep", no_sleep)

    result = await youtube_service.YouTubeService.get_title(YOUTUBE_TEST_URL)
    assert result is None
    assert len(calls) == 3


@pytest.mark.asyncio
async def test_get_title_retries_403_then_succeeds(monkeypatch):
    """Transient 403: second attempt succeeds, title returned."""
    calls = []

    class FlakyYouTube:
        def __init__(self, url):
            calls.append(url)
            if len(calls) < 2:
                raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
            self.title = "Recovered title"

    async def no_sleep(*args, **kwargs):
        pass

    monkeypatch.setattr(youtube_service, "YouTube", FlakyYouTube)
    monkeypatch.setattr(asyncio, "sleep", no_sleep)

    result = await youtube_service.YouTubeService.get_title(YOUTUBE_TEST_URL)
    assert result == "Recovered title"
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_get_title_no_retry_on_non_http_error(monkeypatch):
    """Non-HTTP error: no retry, single attempt, None returned."""
    calls = []

    def failing_youtube(url):
        calls.append(url)
        raise ValueError("boom")

    monkeypatch.setattr(youtube_service, "YouTube", failing_youtube)

    result = await youtube_service.YouTubeService.get_title(YOUTUBE_TEST_URL)
    assert result is None
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_download_audio_retries_403_then_succeeds(monkeypatch, tmp_path):
    """Transient 403 on download: retried, file saved on second attempt."""
    calls = []

    def flaky_download(url, output_path):
        calls.append(url)
        if len(calls) < 2:
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        Path(output_path).write_bytes(b"audio")
        return True

    async def no_sleep(*args, **kwargs):
        pass

    monkeypatch.setattr(youtube_service, "_download_audio_sync", flaky_download)
    monkeypatch.setattr(asyncio, "sleep", no_sleep)

    output_file = f"{tmp_path}{os.sep}audio.webm"
    result = await youtube_service.YouTubeService.download_audio("https://example.com/video", output_file)
    assert result is True
    assert len(calls) == 2
    assert Path(output_file).read_bytes() == b"audio"