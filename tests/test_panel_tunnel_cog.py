from types import SimpleNamespace

import pytest
from discord.ext import commands

import cogs.panelTunnelCog as panel_tunnel_cog_module
from cogs.panelTunnelCog import PanelTunnelCog
from panel.tunnel import TunnelError

QUICK_TUNNEL_URL = "https://example-words-123.trycloudflare.com"


class FakeTunnel:
    running = False

    def __init__(self, url=QUICK_TUNNEL_URL, error=None):
        self.url = url
        self.error = error
        self.ttl_seconds = None

    async def start(self, ttl_seconds):
        self.ttl_seconds = ttl_seconds
        if self.error is not None:
            raise self.error
        return self.url

    async def stop(self):
        pass


class FakeContext:
    def __init__(self, administrator=False):
        self.messages = []
        self.permissions = SimpleNamespace(administrator=administrator)

    async def send(self, message):
        self.messages.append(message)


@pytest.mark.asyncio
async def test_panel_command_sends_link(monkeypatch):
    monkeypatch.setattr(panel_tunnel_cog_module, "REQUIRE_ADMIN_FOR_TUNNEL", False)
    monkeypatch.setattr(panel_tunnel_cog_module, "TUNNEL_TTL_MINUTES", 15)
    cog = PanelTunnelCog(None)
    tunnel = FakeTunnel()
    cog.tunnel = tunnel
    ctx = FakeContext()

    await cog.panel.callback(cog, ctx)

    assert tunnel.ttl_seconds == 900
    assert QUICK_TUNNEL_URL in ctx.messages[0]
    assert ctx.messages[0] == f"Panel tunnel is available at: {QUICK_TUNNEL_URL}\n"


@pytest.mark.asyncio
async def test_panel_command_reports_start_error():
    cog = PanelTunnelCog(None)
    cog.tunnel = FakeTunnel(error=TunnelError("missing cloudflared"))
    ctx = FakeContext()

    await cog.panel.callback(cog, ctx)

    assert ctx.messages == ["Could not open the panel tunnel: missing cloudflared"]


@pytest.mark.asyncio
async def test_panel_command_rejects_non_admin_when_required(monkeypatch):
    monkeypatch.setattr(panel_tunnel_cog_module, "REQUIRE_ADMIN_FOR_TUNNEL", True)
    cog = PanelTunnelCog(None)
    cog.tunnel = FakeTunnel()
    ctx = FakeContext(administrator=False)

    with pytest.raises(commands.MissingPermissions) as exc_info:
        await cog.panel.callback(cog, ctx)

    await cog.panel_error(ctx, exc_info.value)

    assert cog.tunnel.ttl_seconds is None
    assert ctx.messages == ["Only server administrators can open the panel tunnel."]


@pytest.mark.asyncio
async def test_panel_command_allows_admin_when_required(monkeypatch):
    monkeypatch.setattr(panel_tunnel_cog_module, "REQUIRE_ADMIN_FOR_TUNNEL", True)
    monkeypatch.setattr(panel_tunnel_cog_module, "TUNNEL_TTL_MINUTES", 15)
    cog = PanelTunnelCog(None)
    cog.tunnel = FakeTunnel()
    ctx = FakeContext(administrator=True)

    await cog.panel.callback(cog, ctx)

    assert cog.tunnel.ttl_seconds == 900
    assert QUICK_TUNNEL_URL in ctx.messages[0]

