import asyncio

import pytest

import panel.tunnel as tunnel_module
from panel.tunnel import QuickTunnel, TunnelError

QUICK_TUNNEL_URL = "https://example-words-123.trycloudflare.com"


class FakeStdout:
    def __init__(self, lines):
        self.lines = list(lines)

    async def readline(self):
        if self.lines:
            return self.lines.pop(0)
        return b""


class FakeProcess:
    def __init__(self, lines):
        self.stdout = FakeStdout(lines)
        self.returncode = None
        self.terminated = False
        self.killed = False
        self.wait_called = asyncio.Event()

    def terminate(self):
        self.terminated = True
        self.returncode = 0

    def kill(self):
        self.killed = True
        self.returncode = -9

    async def wait(self):
        self.wait_called.set()
        return self.returncode


def patch_cloudflared(monkeypatch, process, calls):
    async def fake_exec(*args, **kwargs):
        calls.append((args, kwargs))
        return process

    monkeypatch.setattr(tunnel_module.shutil, "which", lambda name: "/usr/bin/cloudflared")
    monkeypatch.setattr(tunnel_module.asyncio, "create_subprocess_exec", fake_exec)


@pytest.mark.asyncio
async def test_start_reads_url_and_reuses_process(monkeypatch):
    process = FakeProcess([
        b"INF Requesting new quick Tunnel\n",
        f"INF | {QUICK_TUNNEL_URL} |\n".encode(),
    ])
    calls = []
    patch_cloudflared(monkeypatch, process, calls)
    tunnel = QuickTunnel("0.0.0.0", 6769, startup_timeout=1)

    first = await tunnel.start(60)
    second = await tunnel.start(60)

    assert first == second == QUICK_TUNNEL_URL
    assert len(calls) == 1
    args, kwargs = calls[0]
    assert args == (
        "cloudflared",
        "tunnel",
        "--no-autoupdate",
        "--url",
        "http://127.0.0.1:6769",
    )
    assert kwargs["stdout"] == asyncio.subprocess.PIPE
    assert kwargs["stderr"] == asyncio.subprocess.STDOUT

    await tunnel.stop()
    assert process.terminated
    assert not tunnel.running


@pytest.mark.asyncio
async def test_start_fails_when_cloudflared_is_missing(monkeypatch):
    async def fail_exec(*args, **kwargs):
        raise AssertionError("process should not start")

    monkeypatch.setattr(tunnel_module.shutil, "which", lambda name: None)
    monkeypatch.setattr(tunnel_module.asyncio, "create_subprocess_exec", fail_exec)
    tunnel = QuickTunnel("127.0.0.1", 6769)

    with pytest.raises(TunnelError, match="not installed"):
        await tunnel.start(60)


@pytest.mark.asyncio
async def test_start_cleans_up_when_cloudflared_exits(monkeypatch):
    process = FakeProcess([b"INF starting\n"])
    calls = []
    patch_cloudflared(monkeypatch, process, calls)
    tunnel = QuickTunnel("127.0.0.1", 6769, startup_timeout=1)

    with pytest.raises(TunnelError, match="exited before"):
        await tunnel.start(60)

    assert process.terminated
    assert not tunnel.running


@pytest.mark.asyncio
async def test_ttl_stops_process(monkeypatch):
    process = FakeProcess([f"{QUICK_TUNNEL_URL}\n".encode()])
    calls = []
    patch_cloudflared(monkeypatch, process, calls)
    tunnel = QuickTunnel("127.0.0.1", 6769, startup_timeout=1)

    await tunnel.start(0)
    await asyncio.wait_for(process.wait_called.wait(), timeout=1)

    assert process.terminated
    assert not tunnel.running
