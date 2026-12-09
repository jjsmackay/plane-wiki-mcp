"""Page image upload: get the bytes, check them, and run Plane's three-step asset upload.

Plane SDK 0.3.3 has no page asset upload, so ``upload_page_image`` drives the endpoint
through the SDK's authenticated request helpers, as its own ``Workspaces.get_asset`` does,
and posts the bytes to storage without Plane auth, as its work item ``upload_from_bytes`` does.
"""

from __future__ import annotations

import base64
import binascii
import os
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote, urlsplit

import requests
from fastmcp.exceptions import ToolError
from plane_mcp.attachments import UPLOAD_SIZE_LIMIT, fetch_validated_get
from plane_mcp.client import PlaneClientContext

from plane_wiki_mcp.convert.plane_html import UUID_RE
from plane_wiki_mcp.errors import call

SUPPORTED = "PNG, JPEG, GIF or WEBP"
STORAGE_TIMEOUT = 120
_UNSAFE_NAME = re.compile(r"[\x00-\x1f\x7f/\\]")  # control characters and path separators
_EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/webp": "webp"}


@dataclass(frozen=True)
class ImageFile:
    name: str
    content_type: str
    data: bytes


def sniff_type(data: bytes) -> str | None:
    """The image MIME type from the file's signature, or None if it isn't a supported image."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def load_image(url: str | None, data_base64: str | None, name: str | None) -> ImageFile:
    """Fetch or decode the image from exactly one source and check its type and size."""
    if bool(url) == bool(data_base64):
        raise ToolError("Pass exactly one image source: url or data_base64.")
    if data_base64:
        if len(data_base64) > UPLOAD_SIZE_LIMIT * 2:  # base64 is 4/3 the size; refuse before decoding
            raise ToolError(f"data_base64 is too long; the image limit is {UPLOAD_SIZE_LIMIT // 1024 // 1024} MB.")
        data_base64 = data_base64.strip()
        if data_base64[:5].lower() == "data:" and "," in data_base64:  # a data URL: keep the payload
            data_base64 = data_base64.split(",", 1)[1]
        try:
            data = base64.b64decode("".join(data_base64.split()), validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ToolError(f"data_base64 is not valid base64: {exc}") from exc
        default = "image"
    else:
        url = str(url)
        if urlsplit(url).scheme != "https":
            raise ToolError(f"url must be an https URL, got {url!r}.")
        try:
            response = fetch_validated_get(url, max_bytes=UPLOAD_SIZE_LIMIT)
            response.raise_for_status()
        except ValueError as exc:  # unsafe target, HTTP error, timeout or over the limit
            raise ToolError(f"Couldn't fetch {url!r}: {exc}") from exc
        data = response.content
        default = os.path.basename(unquote(urlsplit(url).path).rstrip("/"))
    if not data:
        raise ToolError("The image is empty.")
    if len(data) > UPLOAD_SIZE_LIMIT:
        limit = UPLOAD_SIZE_LIMIT // 1024 // 1024
        raise ToolError(f"The image is {len(data) / 1024 / 1024:.1f} MB; the limit is {limit} MB.")
    content_type = sniff_type(data)
    if content_type is None:
        raise ToolError(f"Not a supported image: upload a {SUPPORTED} file.")
    stem = _UNSAFE_NAME.sub("", os.path.splitext((name or "").strip() or default)[0]).strip(" .") or "image"
    return ImageFile(name=f"{stem}.{_EXTENSIONS[content_type]}", content_type=content_type, data=data)


def upload_page_image(ctx: PlaneClientContext, page_id: str, project_id: str | None, image: ImageFile) -> str:
    """Register, store and confirm ``image`` as an asset of the page; returns the asset id."""
    workspaces: Any = ctx.client.workspaces
    endpoint = f"{ctx.workspace_slug}/assets"
    body: dict[str, Any] = {
        "name": image.name,
        "type": image.content_type,
        "size": len(image.data),
        "entity_type": "PAGE_DESCRIPTION",
        "entity_identifier": page_id,
    }
    if project_id:
        body["project_id"] = project_id
    registered = call("register image", lambda: workspaces._post(endpoint, body))
    try:
        asset_id = registered["asset_id"]
        upload = registered["upload_data"]
        valid = isinstance(asset_id, str) and UUID_RE.match(asset_id) and isinstance(upload["url"], str)
    except (KeyError, TypeError):
        valid = False
    if not valid:
        raise ToolError(f"register image returned an unexpected response: {registered!r:.200}")
    try:
        stored = requests.post(
            upload["url"],
            data=upload.get("fields", {}),
            files={"file": (image.name, image.data, image.content_type)},
            timeout=STORAGE_TIMEOUT,
        )
        stored.raise_for_status()
    except requests.RequestException as exc:
        raise ToolError(f"store image failed: {exc}. Nothing was written to the page.") from exc
    call("confirm image", lambda: workspaces._patch(f"{endpoint}/{asset_id}", {"is_uploaded": True}))
    return asset_id
