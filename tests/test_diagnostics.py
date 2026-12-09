from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastmcp.exceptions import ToolError
from plane.errors.errors import HttpError

from plane_wiki_mcp import __version__
from plane_wiki_mcp.tools import diagnostics


def test_ping() -> None:
    assert diagnostics.ping() == {"server": "Plane Wiki MCP", "version": __version__}


def test_whoami(fake_client, monkeypatch: pytest.MonkeyPatch) -> None:
    users = SimpleNamespace(get_me=lambda: SimpleNamespace(id="u-1", display_name="sam"))
    fake_client(SimpleNamespace(users=users))
    monkeypatch.setattr(diagnostics, "current_workspace", lambda: {"slug": "acme", "connected_via": "oauth"})
    assert diagnostics.whoami() == {
        "user_id": "u-1",
        "display_name": "sam",
        "workspace": "acme",
        "connected_via": "oauth",
    }


def test_whoami_plane_error(fake_client) -> None:
    def boom():
        raise HttpError("nope", 401, {"detail": "bad token"})

    fake_client(SimpleNamespace(users=SimpleNamespace(get_me=boom)))
    with pytest.raises(ToolError, match="HTTP 401"):
        diagnostics.whoami()
