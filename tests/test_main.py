import pytest

import main


@pytest.mark.asyncio
async def test_panel_tunnel_cog_is_not_loaded_when_disabled(monkeypatch):
    loaded = []

    async def fake_load_extension(name):
        loaded.append(name)

    monkeypatch.setattr(main.bot, "load_extension", fake_load_extension)
    monkeypatch.setattr(main, "PANEL_TUNNEL_ENABLED", False)

    await main.on_ready()

    assert loaded == ["cogs.musicCog"]


@pytest.mark.asyncio
async def test_panel_tunnel_cog_is_loaded_when_enabled(monkeypatch):
    loaded = []

    async def fake_load_extension(name):
        loaded.append(name)

    monkeypatch.setattr(main.bot, "load_extension", fake_load_extension)
    monkeypatch.setattr(main, "PANEL_TUNNEL_ENABLED", True)

    await main.on_ready()

    assert loaded == ["cogs.musicCog", "cogs.panelTunnelCog"]
