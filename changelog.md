# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-12-27

### Added

#### Docker Support
- **Dockerfile** - Multi-stage build with Python 3.14-slim, pre-installed ffmpeg for audio processing
- **docker-compose.yml** - One-command deployment with automatic restart policy
- **.dockerignore** - Optimized build context excluding unnecessary files
- Container exposes admin panel on port `6769` with `PANEL_HOST=0.0.0.0` for external access

#### Admin Panel
- **Browser-based control panel** - FastAPI application served alongside the Discord bot
- **Live queue view** - Real-time display of currently playing track and upcoming queue
- **Track management:**
  - Add tracks directly from the panel
  - Skip currently playing track
  - Remove tracks from queue
  - Remove tracks by index position
- **Playback control:**
  - Join voice channel remotely
  - Leave voice channel remotely
- **Status monitoring** - Bot connection status and current playback state
- **Visual enhancements:**
  - Track thumbnails for currently playing media
  - Toast notifications for errors and feedback
- **Auto-cleanup** - State cleared automatically after disconnect

### Changed

#### Configuration
- **Environment variables refactored** - Simplified dotenv loading with `.env.example` template
- **New configuration options:**
  - `PANEL_PORT` - Admin panel port (default: `6769`)
  - `PANEL_HOST` - Admin panel bind address (default: `0.0.0.0` in Docker)
- Removed legacy `.env.development` priority loading in favor of standard `.env`

#### Dependencies
- Added `fastapi==0.115.6` - Web framework for admin panel
- Added `uvicorn==0.34.0` - ASGI server for running the panel

### Documentation

- **README overhaul:**
  - Added Table of Contents for easier navigation
  - Updated installation instructions with `.env.example` copy step
  - Improved configuration documentation

---

## [1.0.0] - Previous Release

Initial public release.
