"""The one seam between tools and Plane: tools call ``plane()``; tests patch it here."""

from __future__ import annotations

from plane_mcp.client import PlaneClientContext, get_plane_client_context


def plane() -> PlaneClientContext:
    """Plane client and workspace slug for the current request (upstream builds it from the token)."""
    return get_plane_client_context()
