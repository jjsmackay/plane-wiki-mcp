"""Opt-in: run against a real workspace with `uv run pytest -m live`.

Needs PLANE_LIVE_BASE_URL, PLANE_LIVE_API_KEY and PLANE_LIVE_WORKSPACE_SLUG (separate from the
server's own variables, which the test suite replaces with fakes). Creates one scratch page and
deletes it afterwards.
"""

from __future__ import annotations

import os

import pytest
from fastmcp.exceptions import ToolError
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
        assert pages_read.page_read_md(created["id"])["markdown"] == BODY + "\nmore\n\n## Added\n\nnew\n"
        with pytest.raises(ToolError, match="changed since you read it"):
            pages_write.page_replace_md(created["id"], "stale", read["updated_at"])
        assert replaced["updated_at"] != read["updated_at"]
    finally:
        client.pages.archive_workspace_page(slug, created["id"])
        client.pages.delete_workspace_page(slug, created["id"])
