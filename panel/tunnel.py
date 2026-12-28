import asyncio
import re
import shutil

_QUICK_TUNNEL_URL = re.compile(r"https://[a-z0-9-]+[.]trycloudflare[.]com", re.IGNORECASE)


class TunnelError(Exception):
    """Raised when a quick tunnel cannot be started or stopped."""


class QuickTunnel:
    def __init__(self, host: str, port: int, startup_timeout: float = 30.0):
        self.host = host
        self.port = port
        self.startup_timeout = startup_timeout
        self.process: asyncio.subprocess.Process | None = None
        self.url: str | None = None
        self._lock = asyncio.Lock()
        self._output_task: asyncio.Task | None = None
        self._expiry_task: asyncio.Task | None = None

    @property
    def running(self) -> bool:
        return self.process is not None and self.process.returncode is None

    async def start(self, ttl_seconds: float) -> str:
        async with self._lock:
            if self.running:
                if self.url is None:
                    raise TunnelError("Tunnel is starting; try again in a moment.")
                return self.url

            await self._stop_locked()
            if shutil.which("cloudflared") is None:
                raise TunnelError("cloudflared is not installed or not on PATH.")

            target_host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(self.host, self.host)
            if ":" in target_host:
                target_host = f"[{target_host}]"
            target_url = f"http://{target_host}:{self.port}"

            try:
                self.process = await asyncio.create_subprocess_exec(
                    "cloudflared",
                    "tunnel",
                    "--no-autoupdate",
                    "--url",
                    target_url,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.STDOUT,
                )
                self.url = await self._wait_for_url(self.process)
            except asyncio.CancelledError:
                await self._stop_locked()
                raise
            except TunnelError:
                await self._stop_locked()
                raise
            except Exception as exc:
                await self._stop_locked()
                raise TunnelError("Could not start cloudflared.") from exc

            if self.url is None:
                await self._stop_locked()
                raise TunnelError("cloudflared did not provide a tunnel URL.")
            self._output_task = asyncio.create_task(self._drain_output(self.process))
            self._expiry_task = asyncio.create_task(self._expire(self.process, ttl_seconds))
            return self.url

    async def stop(self) -> None:
        async with self._lock:
            await self._stop_locked()

    async def _wait_for_url(self, process: asyncio.subprocess.Process) -> str:
        if process.stdout is None:
            raise TunnelError("Could not read cloudflared output.")

        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.startup_timeout
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                raise TunnelError("Timed out waiting for the quick tunnel URL.")
            try:
                line = await asyncio.wait_for(process.stdout.readline(), remaining)
            except asyncio.TimeoutError as exc:
                raise TunnelError("Timed out waiting for the quick tunnel URL.") from exc
            if not line:
                raise TunnelError("cloudflared exited before providing a tunnel URL.")
            match = _QUICK_TUNNEL_URL.search(line.decode("utf-8", errors="replace"))
            if match:
                return match.group(0)

    async def _drain_output(self, process: asyncio.subprocess.Process) -> None:
        if process.stdout is None:
            return
        while await process.stdout.readline():
            pass

    async def _expire(self, process: asyncio.subprocess.Process, ttl_seconds: float) -> None:
        await asyncio.sleep(ttl_seconds)
        async with self._lock:
            if self.process is process:
                await self._stop_locked()

    async def _stop_locked(self) -> None:
        current_task = asyncio.current_task()
        tasks = [
            task
            for task in (self._output_task, self._expiry_task)
            if task is not None and task is not current_task and not task.done()
        ]
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._output_task = None
        self._expiry_task = None

        process = self.process
        self.process = None
        self.url = None
        if process is None:
            return

        if process.returncode is None:
            try:
                process.terminate()
            except ProcessLookupError:
                pass
        try:
            await asyncio.wait_for(process.wait(), timeout=5.0)
        except asyncio.TimeoutError:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()
