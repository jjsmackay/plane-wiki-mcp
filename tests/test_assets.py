from __future__ import annotations

import base64
from types import SimpleNamespace
from typing import Any

import pytest
import requests
from fastmcp.exceptions import ToolError
from plane_mcp.client import PlaneClientContext

from plane_wiki_mcp import assets
from tests.fakes import PNG, FakePlane, not_found

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 20
GIF = b"GIF89a" + b"\x00" * 20
WEBP = b"RIFF\x10\x00\x00\x00WEBPVP8 " + b"\x00" * 10


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


@pytest.mark.parametrize(
    ("data", "kind"),
    [
        (PNG, "image/png"),
        (JPEG, "image/jpeg"),
        (GIF, "image/gif"),
        (b"GIF87a" + GIF[6:], "image/gif"),
        (WEBP, "image/webp"),
    ],
)
def test_sniff_supported(data: bytes, kind: str) -> None:
    assert assets.sniff_type(data) == kind


@pytest.mark.parametrize(
    "data", [b'<svg xmlns="http://www.w3.org/2000/svg"/>', b"%PDF-1.7", b"hello", b"RIFF\x00\x00\x00\x00WAVE", b""]
)
def test_sniff_unsupported(data: bytes) -> None:
    assert assets.sniff_type(data) is None


@pytest.mark.parametrize(
    ("url", "data", "match"),
    [
        (None, None, "exactly one"),
        ("https://x.test/a.png", b64(PNG), "exactly one"),
        ("http://x.test/a.png", None, "https"),
    ],
)
def test_load_refuses_sources(url: str | None, data: str | None, match: str) -> None:
    with pytest.raises(ToolError, match=match):
        assets.load_image(url, data, None)


def test_load_base64_names_by_type() -> None:
    img = assets.load_image(None, b64(PNG)[:8] + "\n " + b64(PNG)[8:], "diagram.jpeg")
    assert img == assets.ImageFile("diagram.png", "image/png", PNG)  # whitespace ignored; extension follows the bytes
    assert assets.load_image(None, b64(GIF), None).name == "image.gif"


@pytest.mark.parametrize(
    ("data", "match"), [("not base64!", "not valid base64"), (b64(b"%PDF-1.7"), "PNG, JPEG"), ("  \n", "empty")]
)
def test_load_base64_refuses(data: str, match: str) -> None:
    with pytest.raises(ToolError, match=match):
        assets.load_image(None, data, None)


def test_load_refuses_over_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(assets, "UPLOAD_SIZE_LIMIT", 10)
    with pytest.raises(ToolError, match="limit"):
        assets.load_image(None, b64(PNG), None)


def _fetch(monkeypatch: pytest.MonkeyPatch, result: Any) -> list[str]:
    seen: list[str] = []

    def fetch(url: str, max_bytes: int) -> Any:
        seen.append(url)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(assets, "fetch_validated_get", fetch)
    return seen


def test_load_url(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _fetch(monkeypatch, SimpleNamespace(content=JPEG, raise_for_status=lambda: None))
    img = assets.load_image("https://cdn.test/shots/front.webp?x=1", None, None)
    assert seen == ["https://cdn.test/shots/front.webp?x=1"]
    assert (img.name, img.content_type) == ("front.jpg", "image/jpeg")


def test_load_url_refuses_unsafe_target(monkeypatch: pytest.MonkeyPatch) -> None:
    _fetch(monkeypatch, ValueError("Hostname 'intranet' resolves to a private/reserved address (10.0.0.1)"))
    with pytest.raises(ToolError, match="private"):
        assets.load_image("https://intranet/a.png", None, None)


def test_load_url_refuses_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> None:
        raise ValueError("Request failed with HTTP 404")

    _fetch(monkeypatch, SimpleNamespace(content=b"", raise_for_status=fail))
    with pytest.raises(ToolError, match="404"):
        assets.load_image("https://cdn.test/missing.png", None, None)


@pytest.fixture
def storage(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    posts: list[dict[str, Any]] = []

    def post(url: str, data: Any, files: Any, timeout: int) -> Any:
        posts.append({"url": url, "data": data, "files": files})
        return SimpleNamespace(raise_for_status=lambda: None)

    monkeypatch.setattr(assets.requests, "post", post)
    return posts


def _ctx(fake: FakePlane) -> PlaneClientContext:
    return PlaneClientContext(client=fake.client(), workspace_slug="acme")


def test_upload_workspace_page(storage: list[dict[str, Any]]) -> None:
    fake = FakePlane()
    asset_id = assets.upload_page_image(_ctx(fake), "w1", None, assets.ImageFile("a.png", "image/png", PNG))
    (endpoint, body), (confirm, patch) = fake.asset_posts
    assert endpoint == "acme/assets"
    assert body == {
        "name": "a.png",
        "type": "image/png",
        "size": len(PNG),
        "entity_type": "PAGE_DESCRIPTION",
        "entity_identifier": "w1",
    }
    assert storage == [
        {"url": "https://storage.test/", "data": {"key": asset_id}, "files": {"file": ("a.png", PNG, "image/png")}}
    ]
    assert (confirm, patch) == (f"acme/assets/{asset_id}", {"is_uploaded": True})


def test_upload_project_page_sends_project(storage: list[dict[str, Any]]) -> None:
    fake = FakePlane()
    assets.upload_page_image(_ctx(fake), "pp1", "p1", assets.ImageFile("a.png", "image/png", PNG))
    assert fake.asset_posts[0][1]["project_id"] == "p1"


def test_upload_register_error_names_step(storage: list[dict[str, Any]]) -> None:
    fake = FakePlane()
    fake.register_error = not_found("Page")
    with pytest.raises(ToolError, match="register image failed"):
        assets.upload_page_image(_ctx(fake), "nope", None, assets.ImageFile("a.png", "image/png", PNG))
    assert storage == []


def test_upload_storage_error_skips_confirm(monkeypatch: pytest.MonkeyPatch) -> None:
    def post(*args: Any, **kwargs: Any) -> Any:
        raise requests.ConnectionError("boom")

    monkeypatch.setattr(assets.requests, "post", post)
    fake = FakePlane()
    with pytest.raises(ToolError, match="store image failed"):
        assets.upload_page_image(_ctx(fake), "w1", None, assets.ImageFile("a.png", "image/png", PNG))
    assert len(fake.asset_posts) == 1  # registered, never confirmed


@pytest.mark.parametrize("prefix", ["data:image/png;base64,", "\n DATA:image/png;base64,"])
def test_load_accepts_data_url(prefix: str) -> None:
    assert assets.load_image(None, prefix + b64(PNG), None).data == PNG


def test_load_refuses_long_base64_before_decoding(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(assets, "UPLOAD_SIZE_LIMIT", 10)
    monkeypatch.setattr(assets.base64, "b64decode", lambda *a, **k: pytest.fail("decoded"))
    with pytest.raises(ToolError, match="too long"):
        assets.load_image(None, "A" * 21, None)


@pytest.mark.parametrize(
    ("url", "name"),
    [
        ("https://cdn.test/My%20Diagram.png", "My Diagram.png"),
        ("https://x.test/a%2F..%2F..%2Fevil.png", "evil.png"),
        ("https://x.test/bad%0Aname%5C.png", "badname.png"),
        ("https://x.test/", "image.png"),
    ],
)
def test_load_url_name_is_unquoted_and_safe(monkeypatch: pytest.MonkeyPatch, url: str, name: str) -> None:
    _fetch(monkeypatch, SimpleNamespace(content=PNG, raise_for_status=lambda: None))
    assert assets.load_image(url, None, None).name == name


def test_given_name_is_made_safe() -> None:
    assert assets.load_image(None, b64(PNG), "../x/\ty.png").name == "xy.png"


@pytest.mark.parametrize(
    "response",
    [
        None,
        "<html>",
        {"asset_id": "0b1f6d1e-6f0e-4f0a-9d63-2f3c1f6f2a11"},
        {"asset_id": "0b1f6d1e-6f0e-4f0a-9d63-2f3c1f6f2a11", "upload_data": {}},
        {"asset_id": None, "upload_data": {"url": "https://s.test/"}},
        {"asset_id": "None", "upload_data": {"url": "https://s.test/"}},
    ],
)
def test_upload_unexpected_register_response(storage: list[dict[str, Any]], response: Any) -> None:
    ctx = PlaneClientContext(
        client=SimpleNamespace(workspaces=SimpleNamespace(_post=lambda endpoint, body: response)), workspace_slug="acme"
    )
    with pytest.raises(ToolError, match="unexpected response"):
        assets.upload_page_image(ctx, "w1", None, assets.ImageFile("a.png", "image/png", PNG))
    assert storage == []
