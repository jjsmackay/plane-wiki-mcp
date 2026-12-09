"""Entrypoint: ``python -m plane_wiki_mcp [stdio|http]`` (default http)."""

from __future__ import annotations

import logging
import os
import sys

DEFAULT_PORT = 8212
HTTP_REQUIRED = (
    "PLANE_OAUTH_PROVIDER_BASE_URL",
    "PLANE_OAUTH_PROVIDER_CLIENT_ID",
    "PLANE_OAUTH_PROVIDER_CLIENT_SECRET",
    "PLANE_OAUTH_PROVIDER_JWT_SIGNING_KEY",
)


def _require(mode: str, names: tuple[str, ...]) -> None:
    missing = [n for n in names if not os.getenv(n)]
    if missing:
        raise SystemExit(f"{mode} mode needs {', '.join(missing)} set")


def _json_logging() -> None:
    """Log as the official server does. Importing its __main__ applies its JSON
    format to the fastmcp logger; we extend it to uvicorn the same way it does."""
    from plane_mcp.__main__ import JSONFormatter, UserContextFilter

    for name in ("uvicorn", "uvicorn.error"):
        log = logging.getLogger(name)
        log.handlers.clear()
        log.setLevel(logging.INFO)
        log.propagate = False  # uvicorn.error would otherwise also print via uvicorn
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(JSONFormatter())
        handler.addFilter(UserContextFilter())
        log.addHandler(handler)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    mode = args[0] if args else "http"

    if mode == "stdio":
        _require("stdio", ("PLANE_API_KEY", "PLANE_WORKSPACE_SLUG"))
        from plane_wiki_mcp.server import get_stdio_mcp

        get_stdio_mcp().run()
        return

    if mode == "http":
        import uvicorn

        from plane_wiki_mcp.app import create_app

        _require("http", HTTP_REQUIRED)
        _json_logging()
        port = int(os.getenv("PLANE_WIKI_MCP_PORT") or DEFAULT_PORT)
        # log_config=None keeps the JSON handlers; uvicorn's default config would replace them.
        # No access log: it would write OAuth callback query strings (code, state) in plain text.
        uvicorn.run(create_app(), host="0.0.0.0", port=port, log_config=None, access_log=False)
        return

    raise SystemExit(f"unknown mode {mode!r}: use 'stdio' or 'http'")


if __name__ == "__main__":
    main()
