"""Admin panel for Beczka — FastAPI app served alongside the Discord bot."""

import asyncio
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

import state
from services.service_detector import detect_service, get_service_instance

app = FastAPI(title="Beczka Admin Panel", docs_url=None, redoc_url=None)

INDEX_HTML_PATH = Path(__file__).parent / "templates" / "index.html"

# Caps concurrent title fetches so a panel refresh can't burst-request YouTube
_TITLE_FETCH_LIMIT = 4
_title_semaphore = asyncio.Semaphore(_TITLE_FETCH_LIMIT)


async def _resolve_title(url: str) -> dict | None:
    """Resolve a single URL to {url, title, thumbnail}. Returns None for playlists.
    Uses state.title_cache to avoid re-fetching."""
    detected = detect_service(url)
    service = get_service_instance(detected) if detected else None
    thumbnail = service.get_thumbnail_url(url) if service else None

    if url in state.title_cache:
        return {"url": url, "title": state.title_cache[url], "thumbnail": thumbnail}

    if service is None:
        return {"url": url, "title": url, "thumbnail": None}

    if await service.is_playlist(url):
        return None

    async with _title_semaphore:
        title = await service.get_title(url)
    if title is not None:
        state.title_cache[url] = title
    return {"url": url, "title": title or url, "thumbnail": thumbnail}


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
        title = await service.get_title(url)
        if title is not None:
            state.title_cache[url] = title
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


async def _noop():
    return None
