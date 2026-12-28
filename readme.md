# Beczka - A Self-hosted music bot for your Discord server

**Beczka** is a simple music bot for Discord, that runs 100% on your machine. Play any music from YouTube directly on your Discord server. Also supports playlists.

Nothing less, nothing more. Simple as. 

## Table of Contents

- [Features](#features)
- [How does it work?](#how-does-it-work)
- [Available Commands](#available-commands)
- [Quick Start](#quick-start)
  - [Requirements](#requirements)
  - [Installation](#installation)
  - [Docker](#docker)
- [Usage](#usage)
  - [Basic Commands](#basic-commands)
  - [Playlists](#playlists)
- [Admin Panel](#admin-panel)
- [Panel Tunnel Flags](#panel-tunnel-flags)
- [Configuration](#configuration)
  - [Environment Variables](#environment-variables)
  - [Multiple Prefixes](#multiple-prefixes)
  - [How to Update?](#how-to-update)
  - [Supported Versions](#supported-versions)
- [Supported Platforms](#supported-platforms)
- [Troubleshooting](#troubleshooting)
  - [Bot doesn't respond to commands](#bot-doesnt-respond-to-commands)
  - [Bot doesn't join voice channel](#bot-doesnt-join-voice-channel)
  - [Music doesn't play](#music-doesnt-play)
  - [Installation dependency errors](#installation-dependency-errors)
- [License](#license)
- [Support](#support)
- [AI Usage](#ai-usage)

## Features

- **100% self-hosted** - Runs locally on your machine [^1]
- **Your own API key** - you have full control over what happens.
- **Play any music available on YouTube** - no matter the length.
- **Browser-based admin panel** - control playback and queue from your browser.
- **Docker support** - one-command deployment with docker-compose.

## How does it work?

When you play music through Beczka, the following sequence of events happens:

   1. Audio from the provided YouTube URL is downloaded into 'audio.webm' file. You can find it in data/audio/ directory. 
   2. The bot then uses FFmpeg to turn audio from the file into Discord output.

It really is that simple. Beczka runs locally and keeps its working files on your machine.[^1]

Only a single file ever gets stored on your machine - download only happens when it is needed, never before. When you get to the next track, the file is overwritten. 

[^1]: The optional [panel quick tunnel](#panel-tunnel-flags) exposes the admin's panel publicly through Cloudflare's network. Beczka does not add persistent storage for tunnel traffic; Cloudflare may process network metadata and logs under its own policies. If disabled, everything happens 100% locally, and nothing ever leaves your device.

## Available Commands

| Command | Description | 
|---------|-------------|
| `!play <url>` | Play a track or playlist from YouTube | 
| `!join` | Join your voice channel |
| `!queue` | Show current queue (max 5 tracks) | 
| `!skip` | Skip currently playing track | 
| `!clear` | Clear the entire queue | 
| `!shuffle` | Randomly shuffle the queue | 
| `!remove <index>` | Remove a track from queue by position |
| `!move <from> <to>` | Move a track to a different position in queue |
| `!leave` | Bot leaves the voice channel | 
| `!panel` | Create a temporary quick tunnel to the admin panel (enabled by default; opt out with `PANEL_TUNNEL_ENABLED=false`) |
| `!panelstop` | Close the temporary quick tunnel to the admin panel |
| `!help [page]` | Show available commands (paginated) |

## Quick Start

### Requirements
- Python 3.8 or higher
- pip (Python package manager)
- [FFmpeg](https://ffmpeg.org/)
- Discord bot token (from [Discord Developer Portal](https://discord.com/developers/applications))

Or just [Docker](https://www.docker.com/) with Docker Compose - no local Python or FFmpeg needed.

### Installation

1. **Download the latest version** from [Releases](https://github.com/Meekr0/beczka/releases) and unzip it into a folder of your choice. 

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

   You also might want to consider using a virtual environment to isolate any python dependencies.

  Windows: 
  ```bash
  python -m venv venv
  venv\Scripts\activate
  ```

  Linux/MacOs:
  ```bash
  python -m venv venv
  source venv/bin/activate
  ```

3. **Configure the bot:**
   - Copy the template: `cp .env.example .env` or manually (ctrl+c, ctrl+v)
   - Open `.env` with a text editor of your choice
   - Edit the following variable:
   - `DISCORD_TOKEN`: Your bot token, generated from [Discord Developer Portal](https://discord.com/developers/applications)
   - Edit any other variables you might want to change

4. **Run the bot:**
   ```bash
   python main.py
   ```

5. **Invite bot to your server:**
   - In Discord Developer Portal, go to "OAuth2" > "URL Generator"
   - Select permissions: `Send Messages`, `Connect`, `Speak`
   - Generate the URL and use it to add the bot to your server

### Docker

Alternatively, run Beczka with Docker - no local Python or FFmpeg required:

1. **Download the latest version** from [Releases](https://github.com/Meekr0/beczka/releases) and unzip it.
2. **Configure the bot:** copy `.env.example` to `.env` and set `DISCORD_TOKEN` (and optionally `DISCORD_PREFIX`).
3. **Start the bot:**
   ```bash
   docker compose up -d
   ```
   The admin panel is exposed on port `6769`.

## Usage

### Basic Commands

1. **Join voice channel** - use `!join` while in a voice channel, or simply use `!play`
2. **Play music:**
   ```
   !play <Youtube-Video-URL>
   ```

3. **Manage queue:**
   ```
   !queue           # Show queue
   !skip            # Skip track
   !clear           # Clear queue
   !shuffle         # Shuffle queue
   !remove <index>  # Remove track at position
   !move <from> <to> # Move track to new position
   ```

4. **End session:**
   ```
   !leave       # Bot leaves voice channel
   ```

5. **Get help:**
   ```
   !help        # Show commands (page 1)
   !help 2      # Show commands (page 2)
   ```

6. **Admin panel tunnel** (access panel from outside your network):
   ```
   !panel       # Open tunnel, get public URL
   !panelstop   # Close tunnel
   ```
   Requires `cloudflared` on PATH. Tunnel auto-closes after `PANEL_TUNNEL_TTL_MINUTES` (default: 240 min). See [Panel Tunnel Flags](#panel-tunnel-flags) for configuration.

### Playlists

Bot automatically detects YouTube playlists. When using `!play` with a playlist link:
- All tracks from the playlist will be added to the queue
- Bot will inform you about the number of tracks added
- Playback will start from the first track

## Admin Panel

Beczka ships with a browser-based admin panel, served alongside the Discord bot. Open `http://localhost:6769` (or the host's address) to:

- **See the live queue** - currently playing track and upcoming tracks
- **Manage tracks** - add tracks, skip the current one, remove tracks from the queue
- **Control playback** - join or leave the voice channel remotely
- **Monitor status** - bot connection and playback state

The panel port and bind address are configured via `PANEL_PORT` and `PANEL_HOST`.

## Panel Tunnel Flags

The `!panel` command creates a temporary Cloudflare quick tunnel to the admin panel. Running it while a tunnel is active returns the existing URL without restarting the tunnel. Use `!panelstop` to close it early. `cloudflared` must be installed and available on `PATH`.

- `PANEL_TUNNEL_ENABLED` (default: `true`): Loads the `!panel` and `!panelstop` commands. Set it to `false` to disable them completely.
- `PANEL_TUNNEL_REQUIRE_ADMIN` (default: `false`): Requires Discord administrator permission to run `!panel` and `!panelstop`. It has no effect when `PANEL_TUNNEL_ENABLED=false`, because the commands are not loaded.
- `PANEL_TUNNEL_TTL_MINUTES` (default: `240`): Sets the tunnel lifetime in minutes. The tunnel closes automatically when the time expires.

The `!panel` command posts a public `trycloudflare.com` URL in the command channel. Anyone with that URL can control the panel. The administrator requirement applies only to running the commands, not to using the URL.

## Configuration

### Environment Variables

| Variable | Description | Default Value |
|----------|-------------|---------------|
| `DISCORD_TOKEN` | Discord bot token (required) | - |
| `DISCORD_PREFIX` | Bot command prefix | `!` |
| `PANEL_PORT` | Admin panel port | `6769` |
| `PANEL_HOST` | Admin panel bind address | `0.0.0.0` (Docker) |
| `PANEL_TUNNEL_ENABLED` | Load the `!panel` and `!panelstop` commands; set to `false` to opt out | `true` |
| `PANEL_TUNNEL_REQUIRE_ADMIN` | Require administrator permission for `!panel` and `!panelstop` | `false` |
| `PANEL_TUNNEL_TTL_MINUTES` | Quick tunnel lifetime | `240` |

### Multiple Prefixes

You can set multiple prefixes by separating them with commas:
```
DISCORD_PREFIX=!,?
```
Now the bot will respond to commands starting with `!` or `?`.

### How to Update?

1. Download the latest ZIP from Releases
2. Extract and replace old files
3. Install dependencies (if `requirements.txt` has changed):
   ```bash
   pip install -r requirements.txt
   ```
4. Restart the bot

### Supported Versions

All published versions are available in Releases. You can use older versions if the newer one doesn't work properly.

## Supported Platforms

Currently the bot only supports **YouTube**.

Future support is planned for Spotify and other services.

## Troubleshooting

In general, just **read the messages** the bot sends you. They should be more than enough to diagnose any issues you might encounter.

### Bot doesn't respond to commands
- Check if the bot has proper permissions on the server
- Make sure the command prefix is set correctly
- Check if the bot is online (should be visible as "Online" in the member list)

### Bot doesn't join voice channel
- Make sure **you** are in a voice channel
- Check if the bot has "Connect" permission in the channel
- Bot can only join channels it has access to

### Music doesn't play
- Check if the bot is in a voice channel
- Check if the video or playlist is public

### Installation dependency errors
- Make sure you have the latest pip installed:
  ```bash
  python -m pip install --upgrade pip
  ```

## License

This project is licensed under the MIT License. See the LICENSE file for details.

## Support

If you have questions, issues, or suggestions:
- Check the [Issues](https://github.com/Meekr0/beczka/issues) section
- Create a new issue with a description of the problem
- Include logs from terminal/powershell if possible

## AI Usage

Let me just start by saying that I am a professional software engineer. I am capable of writing code, and **Beczka** is not just vibe-coded slop. 

That being said, I did use some AI for coding purposes. This is primarily a hobby project for me, and a chance to learn some new tricks, as I am not that experienced in Python. 

All the designing and planning was done by me alone. Every line of code was thoroughly reviewed before being allowed into the project. 

All the ideas, especially the bad ones - are mine. I am always open to sugestions.

I do not consider **Beczka** to be *AI-slop*. But I am open to some of you considering it *human-slop*. This is the way of software engineering.

---

**Thank you for using Beczka!** 
