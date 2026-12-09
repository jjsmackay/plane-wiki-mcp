"""page_tree, page_read_md, page_image_read."""

from __future__ import annotations

import mimetypes
from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.utilities.types import Image
from plane.models.pages import Page
from plane_mcp.attachments import IMAGE_READ_LIMIT, READABLE_IMAGE_TYPES
from plane_mcp.tools.workitem import _download

from plane_wiki_mcp import client
from plane_wiki_mcp.convert.html_to_md import html_to_markdown
from plane_wiki_mcp.convert.plane_html import image_refs
from plane_wiki_mcp.errors import call
from plane_wiki_mcp.scope import resolve_scope

PROJECT_DOC = "Project id, identifier or name. Omit for workspace (wiki) pages."


def _node(page: Page) -> dict[str, Any]:
    node: dict[str, Any] = {"id": page.id, "name": page.name, "updated_at": page.updated_at, "children": []}
    if page.archived_at:
        node["archived"] = True
    return node


def _sort(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    nodes.sort(key=lambda n: ((n["name"] or "").lower(), n["id"] or ""))
    for n in nodes:
        _sort(n["children"])
    return nodes


def page_tree(project: str | None = None, include_archived: bool = False) -> dict[str, Any]:
    """Every page in the workspace wiki (grouped by collection) or in one project, nested by parent.

    Each node has id, name, updated_at and children. Use updated_at to tell what changed since a
    previous read. Archived pages are left out unless include_archived is true.
    """
    ctx = client.plane()
    scope = resolve_scope(ctx, project)
    pages = [p for p in scope.list_pages(ctx) if include_archived or not p.archived_at]

    nodes = {p.id: _node(p) for p in pages}
    roots: list[Page] = []
    for page in pages:
        if page.parent_id and page.parent_id in nodes:
            nodes[page.parent_id]["children"].append(nodes[page.id])
        else:
            roots.append(page)

    if scope.project_id is not None:
        project_groups: list[dict[str, Any]] = [{"collection": None, "pages": _sort([nodes[p.id] for p in roots])}]
        return {"scope": scope.describe(), "groups": project_groups}

    listed = call("list collections", lambda: ctx.client.collections.list(ctx.workspace_slug))
    collections = {c.id: c.name for c in listed}
    grouped: dict[str | None, list[dict[str, Any]]] = {}
    for page in roots:
        grouped.setdefault(page.collection_id, []).append(nodes[page.id])
    groups: list[dict[str, Any]] = [
        {"collection": {"id": cid, "name": collections.get(cid)} if cid else None, "pages": _sort(members)}
        for cid, members in grouped.items()
    ]

    # Named collections alphabetically, then ones we can't name, unfiled last.
    def order(group: dict[str, Any]) -> tuple[bool, bool, str]:
        name = (group["collection"] or {}).get("name")
        return (group["collection"] is None, name is None, (name or "").lower())

    groups.sort(key=order)
    return {"scope": scope.describe(), "groups": groups}


def page_read_md(page_id: str, project: str | None = None) -> dict[str, Any]:
    """One page as markdown, with its metadata and the images it embeds.

    Uploaded images appear as ![](plane-asset:<asset-id>); read them with page_image_read.
    Content markdown can't express is kept as raw HTML. Keep updated_at: write tools use it
    to refuse overwriting someone else's newer edit.
    """
    ctx = client.plane()
    page = resolve_scope(ctx, project).retrieve_page(ctx, page_id)
    conversion = html_to_markdown(page.description_html)
    return {
        "id": page.id,
        "name": page.name,
        "parent_id": page.parent_id,
        "collection_id": page.collection_id,
        "updated_at": page.updated_at,
        "is_locked": bool(page.is_locked),
        "archived": bool(page.archived_at),
        "images": [i.as_dict() for i in conversion.images],
        "markdown": conversion.markdown,
    }


def page_image_read(
    page_id: str, asset_id: str, project: str | None = None, as_url: bool = False
) -> Image | dict[str, Any]:
    """An image embedded in a page: inline (PNG, JPEG, GIF, WEBP up to the size limit) or, with
    as_url, a short-lived download URL plus file name and type. asset_id is the id after
    plane-asset: in page_read_md's markdown.
    """
    ctx = client.plane()
    page = resolve_scope(ctx, project).retrieve_page(ctx, page_id)
    if asset_id not in {i.asset_id for i in image_refs(page.description_html) if i.asset_id}:
        raise ToolError(f"Asset {asset_id!r} is not an image in page {page_id!r}. Use an id from page_read_md.")
    # From here on this follows upstream plane_mcp.tools.workitem._read_description_image.
    asset = call("read image", lambda: ctx.client.workspaces.get_asset(ctx.workspace_slug, asset_id))
    name = asset.asset_name or asset_id
    content_type = (asset.asset_type or mimetypes.guess_type(name)[0] or "").split(";")[0].strip().lower()
    if not asset.asset_url:
        raise ToolError(f"Plane returned no download URL for {name!r}; the file may be missing from storage.")
    if as_url:
        return {"asset_id": asset_id, "url": asset.asset_url, "name": name, "content_type": content_type or None}
    if content_type not in READABLE_IMAGE_TYPES:
        raise ToolError(
            f"Can't return {content_type or 'unknown type'} inline ({name!r}); supported: PNG, JPEG, GIF, WEBP. "
            "Pass as_url=true to get a download link."
        )
    try:
        data = _download(asset.asset_url, name)
    except ValueError as exc:  # size limit or fetch failure
        limit = IMAGE_READ_LIMIT // 1024 // 1024
        raise ToolError(f"{exc} Inline images are limited to {limit} MB; pass as_url=true instead.") from exc
    return Image(data=data, format=content_type.removeprefix("image/"))


def register(mcp: FastMCP) -> None:
    for fn in (page_tree, page_read_md, page_image_read):
        mcp.tool(fn, annotations={"readOnlyHint": True})
