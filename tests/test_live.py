"""Opt-in: run against a real workspace with `uv run pytest -m live`.

Needs PLANE_LIVE_BASE_URL, PLANE_LIVE_API_KEY and PLANE_LIVE_WORKSPACE_SLUG (separate from the
server's own variables, which the test suite replaces with fakes). Creates one scratch page, uploads
one image into it, and deletes the page (and with it the image) afterwards.
"""

from __future__ import annotations

import base64
import os

import pytest
from fastmcp.exceptions import ToolError
from fastmcp.utilities.types import Image
from plane.client import PlaneClient

from plane_wiki_mcp.tools import pages_read, pages_write

LIVE = {k: os.environ.get(f"PLANE_LIVE_{k}") for k in ("BASE_URL", "API_KEY", "WORKSPACE_SLUG")}

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not all(LIVE.values()), reason="PLANE_LIVE_* not set"),
]

BODY = """# Live test

Para with **bold** and a [link](https://example.com/).

- [x] done
- [ ] todo

> [!callout|emoji-unicode=💡|background=gray]
>
> inside

| h | i |
| --- | --- |
| a | b |
"""

PNG = base64.b64decode(  # 1x1 red pixel
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
)
PNG_B64 = base64.b64encode(PNG).decode()


def test_write_read_round_trip(fake_client) -> None:
    client = PlaneClient(base_url=str(LIVE["BASE_URL"]), api_key=LIVE["API_KEY"])
    slug = str(LIVE["WORKSPACE_SLUG"])
    fake_client(client, workspace_slug=slug)
    created = pages_write.page_create_md("plane-wiki-mcp live test (safe to delete)", BODY, access="private")
    try:
        read = pages_read.page_read_md(created["id"])
        assert read["markdown"] == BODY
        replaced = pages_write.page_replace_md(created["id"], BODY + "\nmore\n", read["updated_at"])
        reread = pages_read.page_read_md(created["id"])
        assert reread["markdown"] == BODY + "\nmore\n"
        pages_write.page_patch_md(created["id"], reread["updated_at"], "append", "## Added\n\nnew", section="Live test")
        patched = pages_read.page_read_md(created["id"])
        assert patched["markdown"] == BODY + "\nmore\n\n## Added\n\nnew\n"
        uploaded = pages_write.page_image_upload(
            created["id"], patched["updated_at"], data_base64=PNG_B64, name="live", section="Added"
        )
        assert pages_read.page_read_md(created["id"])["markdown"].endswith(f"new\n\n{uploaded['markdown']}\n")
        image = pages_read.page_image_read(created["id"], uploaded["asset_id"])
        assert isinstance(image, Image) and image.data == PNG
        with pytest.raises(ToolError, match="changed since you read it"):
            pages_write.page_replace_md(created["id"], "stale", read["updated_at"])
        assert replaced["updated_at"] != read["updated_at"]
    finally:
        client.pages.archive_workspace_page(slug, created["id"])
        client.pages.delete_workspace_page(slug, created["id"])
