"""FastMCP server factories.

Auth providers come from the official plane-mcp-server package (MIT,
makeplane/plane-mcp-server): we build upstream's own server for each
transport and take its ``auth``, so this server's OAuth and API-key handling
is exactly what the deployed official server runs, env wiring included.
"""

from __future__ import annotations

import os

from fastmcp import FastMCP
from plane_mcp import server as upstream
from plane_mcp.middleware import CoerceArguments, PlaneLoggingMiddleware

from plane_wiki_mcp import SERVER_NAME
from plane_wiki_mcp.tools import register_tools

# Off by default, unlike upstream: page tools carry whole page bodies as arguments.
LOG_PAYLOADS = os.getenv("LOG_PAYLOADS", "false").lower() == "true"

INSTRUCTIONS = (
    "Tools for Plane Pages (the workspace wiki and project pages). "
    "Work items, cycles and modules are served by the official Plane MCP, not here."
)


def _build(name: str, auth=None) -> FastMCP:
    mcp = FastMCP(name, instructions=INSTRUCTIONS, auth=auth)
    mcp.add_middleware(PlaneLoggingMiddleware(include_payloads=LOG_PAYLOADS))
    mcp.add_middleware(CoerceArguments())
    register_tools(mcp)
    return mcp


def get_oauth_mcp(base_path: str) -> FastMCP:
    """OAuth-authenticated server. ``base_path`` is the mount path, prefix included."""
    return _build(SERVER_NAME, auth=upstream.get_oauth_mcp(base_path).auth)


def get_header_mcp() -> FastMCP:
    """API-key-authenticated server (``Authorization: Bearer <key>`` + ``X-Workspace-slug``)."""
    return _build(f"{SERVER_NAME} (api-key)", auth=upstream.get_header_mcp().auth)


def get_stdio_mcp() -> FastMCP:
    """Local development server; credentials come from the environment."""
    return _build(f"{SERVER_NAME} (stdio)")
