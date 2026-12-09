"""ASGI app for the HTTP transport. Route layout follows upstream ``plane_mcp/__main__.py``."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.routing import Mount

from plane_wiki_mcp.server import get_header_mcp, get_oauth_mcp


def path_prefix() -> str:
    prefix = (os.getenv("MCP_PATH_PREFIX") or "").rstrip("/")
    if prefix and not prefix.startswith("/"):
        prefix = "/" + prefix
    return prefix


def create_app() -> Starlette:
    prefix = path_prefix()

    oauth_mcp = get_oauth_mcp(prefix + "/http")
    oauth_app = oauth_mcp.http_app(stateless_http=True)
    header_app = get_header_mcp().http_app(stateless_http=True)

    # base_url already carries the prefix, so the advertised resource stays at /mcp.
    auth = oauth_mcp.auth
    if auth is None:
        raise RuntimeError("OAuth server built without an auth provider")
    well_known = auth.get_well_known_routes(mcp_path="/mcp")

    @asynccontextmanager
    async def lifespan(_app: Starlette):
        async with oauth_app.lifespan(oauth_app), header_app.lifespan(header_app):
            yield

    app = Starlette(
        routes=[
            *well_known,
            Mount(prefix + "/http/api-key", app=header_app),
            Mount(prefix + "/http", app=oauth_app),
        ],
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return app
