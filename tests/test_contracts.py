"""Pin the upstream surface this server imports. A failure here means the
plane-mcp-server pin was bumped and something we rely on moved."""

from __future__ import annotations


def test_upstream_auth_symbols() -> None:
    from fastmcp.server.auth import OAuthProxy, TokenVerifier
    from plane_mcp.auth import PlaneHeaderAuthProvider, PlaneOAuthProvider

    assert issubclass(PlaneOAuthProvider, OAuthProxy)
    assert issubclass(PlaneHeaderAuthProvider, TokenVerifier)
    from plane_mcp.server import get_header_mcp, get_oauth_mcp

    assert isinstance(get_oauth_mcp("/http").auth, PlaneOAuthProvider)
    assert isinstance(get_header_mcp().auth, PlaneHeaderAuthProvider)


def test_claude_ai_redirect_is_allowed_by_default() -> None:
    from plane_mcp.server import get_allowed_client_redirect_uris

    assert "https://claude.ai/*" in get_allowed_client_redirect_uris()


def test_upstream_helpers() -> None:
    from plane_mcp.__main__ import JSONFormatter, UserContextFilter  # noqa: F401
    from plane_mcp.client import PlaneClientContext, current_workspace, get_plane_client_context  # noqa: F401
    from plane_mcp.middleware import CoerceArguments, PlaneLoggingMiddleware  # noqa: F401
    from plane_mcp.server import LOG_PAYLOADS, get_header_mcp, get_oauth_mcp  # noqa: F401

    assert PlaneClientContext._fields == ("client", "workspace_slug")
    assert {"slug", "connected_via"} <= set(current_workspace())


def test_upstream_image_helpers() -> None:
    import inspect

    from plane_mcp.attachments import IMAGE_READ_LIMIT, READABLE_IMAGE_TYPES
    from plane_mcp.tools.workitem import _download

    assert list(inspect.signature(_download).parameters) == ["url", "name"]
    assert IMAGE_READ_LIMIT > 0 and "image/png" in READABLE_IMAGE_TYPES


def test_sdk_asset_upload_surface() -> None:
    """The page image upload drives the asset endpoint through these SDK helpers and constants."""
    import inspect

    from plane.api.workspaces import Workspaces
    from plane_mcp.attachments import UPLOAD_SIZE_LIMIT, fetch_validated_get

    assert list(inspect.signature(Workspaces._post).parameters)[:3] == ["self", "endpoint", "data"]
    assert list(inspect.signature(Workspaces._patch).parameters)[:3] == ["self", "endpoint", "data"]
    assert "max_bytes" in inspect.signature(fetch_validated_get).parameters
    assert UPLOAD_SIZE_LIMIT == 5 * 1024 * 1024


def test_upload_types_match_readable_types() -> None:
    """Upload accepts exactly the image types page_image_read can return inline."""
    from plane_mcp.attachments import READABLE_IMAGE_TYPES

    from plane_wiki_mcp.assets import _EXTENSIONS

    assert set(_EXTENSIONS) == READABLE_IMAGE_TYPES
