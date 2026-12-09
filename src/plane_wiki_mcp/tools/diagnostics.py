"""ping and whoami.

Tools that call plane-sdk are plain ``def``: the SDK is synchronous, and
FastMCP runs sync tools in a worker thread so the event loop never blocks.
"""

from __future__ import annotations

from typing import Any

from fastmcp import FastMCP
from plane_mcp.client import current_workspace

from plane_wiki_mcp import SERVER_NAME, __version__, client
from plane_wiki_mcp.errors import call


def ping() -> dict[str, str]:
    """Liveness check. Returns the server name and version without calling Plane."""
    return {"server": SERVER_NAME, "version": __version__}


def whoami() -> dict[str, Any]:
    """The authenticated Plane user and the workspace this connection is bound to."""
    me = call("whoami", client.plane().client.users.get_me)
    workspace = current_workspace()
    return {
        "user_id": me.id,
        "display_name": me.display_name,
        "workspace": workspace["slug"],
        "connected_via": workspace["connected_via"],
    }


def register(mcp: FastMCP) -> None:
    mcp.tool(ping, annotations={"readOnlyHint": True})
    mcp.tool(whoami, annotations={"readOnlyHint": True})
