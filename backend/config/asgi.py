"""ASGI entry: Django + Django Ninja + read-only MCP in one process."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from django.core.asgi import get_asgi_application

django_asgi_app = get_asgi_application()

from starlette.applications import Starlette
from starlette.routing import Mount

from trading.mcp_server.server import mcp, mcp_asgi_app


@asynccontextmanager
async def lifespan(app: Starlette):
    # Mounted sub-apps do not receive lifespan; start MCP session manager here.
    async with mcp.session_manager.run():
        yield


application = Starlette(
    routes=[
        Mount("/mcp", app=mcp_asgi_app),
        Mount("/", app=django_asgi_app),
    ],
    lifespan=lifespan,
)
