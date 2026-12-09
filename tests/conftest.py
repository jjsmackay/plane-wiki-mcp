from __future__ import annotations

from typing import Any

import pytest


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    """A complete, fake configuration. No Redis: upstream falls back to memory."""
    for name in ("REDIS_URL", "REDIS_HOST", "REDIS_PORT", "MCP_PATH_PREFIX", "PLANE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PLANE_OAUTH_PROVIDER_CLIENT_ID", "test-client")
    monkeypatch.setenv("PLANE_OAUTH_PROVIDER_CLIENT_SECRET", "test-secret")
    monkeypatch.setenv("PLANE_OAUTH_PROVIDER_BASE_URL", "https://wiki.example.test")
    monkeypatch.setenv("PLANE_OAUTH_PROVIDER_JWT_SIGNING_KEY", "test-signing-key-test-signing-key")
    monkeypatch.setenv("PLANE_BASE_URL", "https://api.plane.example.test")
    monkeypatch.setenv("PLANE_WORKSPACE_SLUG", "acme")


@pytest.fixture
def fake_client(monkeypatch: pytest.MonkeyPatch):
    """Install a fake Plane client behind plane_wiki_mcp.client.plane()."""
    from plane_mcp.client import PlaneClientContext

    from plane_wiki_mcp import client as seam

    def install(client: Any, workspace_slug: str = "acme") -> None:
        monkeypatch.setattr(seam, "plane", lambda: PlaneClientContext(client=client, workspace_slug=workspace_slug))

    return install
