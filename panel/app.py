"""Admin panel for Beczka — FastAPI app served alongside the Discord bot."""

import asyncio
import random
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

import state
from services.service_detector import detect_service, get_service_instance

app = FastAPI(title="Beczka Admin Panel", docs_url=None, redoc_url=None)

INDEX_HTML_PATH = Path(__file__).parent / "templates" / "index.html"

# Titles are fetched in the background: the panel responds immediately
# with the cached title or the URL, and missing titles fill in via cache.
# A failed URL is retried at most once per _TITLE_RETRY_COOLDOWN seconds.
_TITLE_RETRY_COOLDOWN = 60.0
_TITLE_LOADING = "Loading title..."
_TITLE_UNAVAILABLE = "Title unavailable"
_pending_title_fetches: set[str] = set()
_title_retry_after: dict[str, float] = {}
_background_tasks: set[asyncio.Task] = set()


async def _resolve_title(url: str) -> dict | None:
    """Resolve a single URL to {url, title, thumbnail}. Returns None for playlists.
    Responds from cache; missing titles are fetched in the background."""
    detected = detect_service(url)
    service = get_service_instance(detected) if detected else None
    thumbnail = service.get_thumbnail_url(url) if service else None

    if url in state.title_cache:
        return {"url": url, "title": state.title_cache[url], "thumbnail": thumbnail}

    if service is None:
        return {"url": url, "title": url, "thumbnail": None}

    if await service.is_playlist(url):
        return None

    _schedule_title_fetch(service, url)
    if url in _pending_title_fetches:
        title = _TITLE_LOADING
    else:
        # Not pending means the fetch failed and the URL is cooling down.
        title = _TITLE_UNAVAILABLE
    return {"url": url, "title": title, "thumbnail": thumbnail}


def _schedule_title_fetch(service, url: str) -> None:
    """Start a background title fetch unless one is running or cooling down."""
    if url in _pending_title_fetches or time.monotonic() < _title_retry_after.get(url, 0):
        return
    _pending_title_fetches.add(url)
    task = asyncio.create_task(_fetch_and_cache_title(service, url))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


async def _fetch_and_cache_title(service, url: str) -> None:
    """Fetch the title and cache it on success. Failures cool down before retry."""
    try:
        title = await service.get_title(url)
        if title is not None:
            state.title_cache[url] = title
            _title_retry_after.pop(url, None)
        else:
            _title_retry_after[url] = time.monotonic() + _TITLE_RETRY_COOLDOWN
    finally:
        _pending_title_fetches.discard(url)


@app.get("/")
async def panel():
    return FileResponse(INDEX_HTML_PATH)


@app.get("/api/queue")
async def get_queue():
    vc = state.voice_client
    result: dict = {
        "current": None,
        "queue": [],
        "bot": {
            "connected": vc is not None,
            "guild": vc.guild.name if vc else None,
            "channel": vc.channel.name if vc else None,
        },
    }

    current = None
    if state.current_url:
        current = _resolve_title(state.current_url)

    queue_tasks = [_resolve_title(url) for url in state.queue]

    resolved = await asyncio.gather(
        current if current else _noop(),
        *queue_tasks,
    )

    result["current"] = resolved[0]
    result["queue"] = [r for r in resolved[1:] if r is not None]

    return result


@app.post("/api/skip")
async def skip():
    vc = state.voice_client
    if vc is None or not vc.is_playing():
        raise HTTPException(status_code=409, detail="Nothing playing")
    vc.stop()
    return {"ok": True}


@app.post("/api/leave")
async def leave():
    vc = state.voice_client
    if vc is None:
        raise HTTPException(status_code=409, detail="Bot is not on a voice channel")
    state.reset_playback()
    await vc.disconnect()
    return {"ok": True}


@app.post("/api/queue")
async def add_to_queue(payload: dict):
    url = payload.get("url", "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL is required")

    vc = state.voice_client
    if vc is None:
        raise HTTPException(
            status_code=409,
            detail="Bot is not on a voice channel. Use !play on Discord first."
        )

    detected = detect_service(url)
    if detected is None:
        raise HTTPException(status_code=400, detail="Unsupported URL")

    service = get_service_instance(detected)

    if await service.is_playlist(url):
        playlist_urls = await service.get_playlist_urls(url)
        valid_urls = [u for u in playlist_urls if detect_service(u) is not None]
        if not valid_urls:
            raise HTTPException(status_code=400, detail="No supported URLs in playlist")
        state.queue.extend(valid_urls)
        added = len(valid_urls)
    else:
        state.queue.append(url)
        _schedule_title_fetch(service, url)
        added = 1

    # If bot is on a voice channel but not playing, start playback
    if not vc.is_playing() and state.last_ctx is not None:
        from cogs.musicCog import playNext
        await playNext(state.last_ctx, vc)

    return {"ok": True, "added": added}


@app.delete("/api/queue/{index}")
async def remove_from_queue(index: int, url: str = ""):
    if index < 0 or index >= len(state.queue):
        raise HTTPException(status_code=404, detail="Invalid index")
    if url and state.queue[index] != url:
        raise HTTPException(status_code=409, detail="Queue changed, refresh")
    removed = state.queue.pop(index)
    return {"removed": removed}

@app.put("/api/queue/move")
async def move_in_queue(payload: dict):
    from_index = payload.get("from_index")
    to_index = payload.get("to_index")
    url = payload.get("url", "")

    if from_index is None or to_index is None:
        raise HTTPException(status_code=400, detail="from_index and to_index are required")
    if not isinstance(from_index, int) or not isinstance(to_index, int):
        raise HTTPException(status_code=400, detail="Indices must be integers")
    if from_index < 0 or from_index >= len(state.queue):
        raise HTTPException(status_code=404, detail="Invalid from_index")
    if to_index < 0 or to_index >= len(state.queue):
        raise HTTPException(status_code=404, detail="Invalid to_index")
    if from_index == to_index:
        return {"ok": True}
    if url and state.queue[from_index] != url:
        raise HTTPException(status_code=409, detail="Queue changed, refresh")

    item = state.queue.pop(from_index)
    state.queue.insert(to_index, item)
    return {"ok": True}

@app.post("/api/queue/shuffle")
async def shuffle_queue():
    random.shuffle(state.queue)
    return {"ok": True}


async def _noop():
    return None
