"""Admin panel for Beczka — FastAPI app served alongside the Discord bot."""

import asyncio
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

import state
from services.service_detector import detect_service, get_service_instance

app = FastAPI(title="Beczka Admin Panel", docs_url=None, redoc_url=None)

INDEX_HTML_PATH = Path(__file__).parent / "templates" / "index.html"


async def _resolve_title(url: str) -> dict | None:
    """Resolve a single URL to {url, title}. Returns None for playlists.
    Uses state.title_cache to avoid re-fetching."""
    if url in state.title_cache:
        return {"url": url, "title": state.title_cache[url]}

    detected = detect_service(url)
    if detected is None:
        return {"url": url, "title": url}

    service = get_service_instance(detected)
    if await service.is_playlist(url):
        return None

    title = await service.get_title(url)
    state.title_cache[url] = title
    return {"url": url, "title": title}


@app.get("/")
async def panel():
    return FileResponse(INDEX_HTML_PATH)


@app.get("/api/queue")
async def get_queue():
    result: dict = {"current": None, "queue": []}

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
