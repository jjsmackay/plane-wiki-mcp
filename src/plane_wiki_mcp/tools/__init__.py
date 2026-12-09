"""Tool registration. Each module exposes ``register(mcp)``."""

from __future__ import annotations

from fastmcp import FastMCP

from plane_wiki_mcp.tools import diagnostics, pages_read, pages_write


def register_tools(mcp: FastMCP) -> None:
    diagnostics.register(mcp)
    pages_read.register(mcp)
    pages_write.register(mcp)
