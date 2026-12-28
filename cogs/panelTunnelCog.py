import asyncio
import os

from discord.ext import commands

from panel.tunnel import QuickTunnel, TunnelError

PANEL_HOST = os.getenv("PANEL_HOST", "127.0.0.1")
PANEL_PORT = int(os.getenv("PANEL_PORT", "6769"))
TUNNEL_TTL_MINUTES = int(os.getenv("PANEL_TUNNEL_TTL_MINUTES", "240"))
REQUIRE_ADMIN_FOR_TUNNEL = os.getenv("PANEL_TUNNEL_REQUIRE_ADMIN", "false").strip().lower() in ("1", "true", "yes", "on")


class PanelTunnelCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.tunnel = QuickTunnel(PANEL_HOST, PANEL_PORT)

    def cog_unload(self):
        if self.tunnel.running:
            asyncio.create_task(self.tunnel.stop())

    @commands.command()
    async def panel(self, ctx):
        if REQUIRE_ADMIN_FOR_TUNNEL:
            await commands.has_permissions(administrator=True).predicate(ctx)

        if self.tunnel.running and self.tunnel.url is not None:
            await ctx.send(f"Panel tunnel is already running at: {self.tunnel.url}\n")
            return

        if TUNNEL_TTL_MINUTES <= 0:
            await ctx.send("PANEL_TUNNEL_TTL_MINUTES must be greater than zero.")
            return

        try:
            url = await self.tunnel.start(TUNNEL_TTL_MINUTES * 60)
        except TunnelError as exc:
            await ctx.send(f"Could not open the panel tunnel: {exc}")
            return

        await ctx.send(
            f"Panel tunnel is available at: {url}\n"
        )

    @commands.command()
    async def panelstop(self, ctx):
        if REQUIRE_ADMIN_FOR_TUNNEL:
            await commands.has_permissions(administrator=True).predicate(ctx)

        if not self.tunnel.running:
            await ctx.send("Panel tunnel is not running.")
            return

        try:
            await self.tunnel.stop()
        except TunnelError as exc:
            await ctx.send(f"Could not close the panel tunnel: {exc}")
            return

        await ctx.send("Panel tunnel closed.")

    @panel.error
    async def panel_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("Only server administrators can open the panel tunnel.")
            return
        raise error

    @panelstop.error
    async def panelstop_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("Only server administrators can close the panel tunnel.")
            return
        raise error


async def setup(bot):
    await bot.add_cog(PanelTunnelCog(bot))
