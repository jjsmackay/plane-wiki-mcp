from __future__ import annotations

import pytest
from starlette.testclient import TestClient

from plane_wiki_mcp.__main__ import main
from plane_wiki_mcp.app import create_app
from plane_wiki_mcp.server import get_header_mcp, get_oauth_mcp, get_stdio_mcp

EXPECTED_TOOLS = {
    "ping",
    "whoami",
    "page_tree",
    "page_read_md",
    "page_image_read",
    "page_create_md",
    "page_replace_md",
    "page_patch_md",
    "page_image_upload",
}


@pytest.mark.parametrize("factory", [lambda: get_oauth_mcp("/http"), get_header_mcp, get_stdio_mcp])
async def test_factories_register_tools(factory) -> None:
    mcp = factory()
    names = {t.name for t in await mcp.list_tools()}
    assert names >= EXPECTED_TOOLS


def _post_mcp(client: TestClient, path: str, headers: dict[str, str] | None = None):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    return client.post(path, json=body, headers={"Accept": "application/json, text/event-stream", **(headers or {})})


def test_oauth_endpoint_challenges_without_token() -> None:
    with TestClient(create_app()) as client:
        r = _post_mcp(client, "/http/mcp")
    assert r.status_code == 401
    assert "resource_metadata" in r.headers.get("www-authenticate", "")


def test_api_key_endpoint_rejects_without_key() -> None:
    with TestClient(create_app()) as client:
        r = _post_mcp(client, "/http/api-key/mcp")
    assert r.status_code == 401


def test_protected_resource_metadata_names_this_server() -> None:
    with TestClient(create_app()) as client:
        r = client.get("/.well-known/oauth-protected-resource/http/mcp")
    assert r.status_code == 200
    assert r.json()["resource"].startswith("https://wiki.example.test/http/mcp")


def test_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MCP_PATH_PREFIX", "/plane-wiki")
    with TestClient(create_app()) as client:
        assert _post_mcp(client, "/plane-wiki/http/mcp").status_code == 401
        assert _post_mcp(client, "/plane-wiki/http/api-key/mcp").status_code == 401
        assert _post_mcp(client, "/http/mcp").status_code == 404
        meta = client.get("/.well-known/oauth-protected-resource/plane-wiki/http/mcp")
    assert meta.status_code == 200
    assert meta.json()["resource"].startswith("https://wiki.example.test/plane-wiki/http/mcp")


@pytest.mark.parametrize("missing", ["PLANE_API_KEY", "PLANE_WORKSPACE_SLUG"])
def test_stdio_requires_credentials(monkeypatch: pytest.MonkeyPatch, missing: str) -> None:
    monkeypatch.setenv("PLANE_API_KEY", "k")
    monkeypatch.setenv("PLANE_WORKSPACE_SLUG", "acme")
    monkeypatch.delenv(missing)
    with pytest.raises(SystemExit, match=missing):
        main(["stdio"])


def test_unknown_mode() -> None:
    with pytest.raises(SystemExit, match="unknown mode"):
        main(["sse"])


def test_http_requires_oauth_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLANE_OAUTH_PROVIDER_JWT_SIGNING_KEY")
    with pytest.raises(SystemExit, match="PLANE_OAUTH_PROVIDER_JWT_SIGNING_KEY"):
        main(["http"])


def test_json_logging_survives_uvicorn(monkeypatch: pytest.MonkeyPatch) -> None:
    import logging

    import uvicorn
    from plane_mcp.__main__ import JSONFormatter

    from plane_wiki_mcp import __main__ as entry

    captured = {}
    monkeypatch.setattr(entry, "create_app", lambda: None, raising=False)

    def fake_run(app, **kwargs):
        uvicorn.Config(app, **kwargs)  # applies uvicorn's logging config, as run() would
        captured.update(kwargs)

    monkeypatch.setattr(uvicorn, "run", fake_run)
    monkeypatch.setattr("plane_wiki_mcp.app.create_app", lambda: None)
    main(["http"])
    assert captured["access_log"] is False
    handlers = logging.getLogger("uvicorn.error").handlers
    assert handlers and isinstance(handlers[0].formatter, JSONFormatter)


def test_payloads_not_logged_by_default() -> None:
    from plane_mcp.middleware import PlaneLoggingMiddleware

    mcp = get_header_mcp()
    logging_mw = [m for m in mcp.middleware if isinstance(m, PlaneLoggingMiddleware)]
    assert logging_mw and logging_mw[0].include_payloads is False
