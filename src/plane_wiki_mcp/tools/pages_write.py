"""page_create_md, page_replace_md."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from plane.models.pages import CreatePage, Page, UpdatePage

from plane_wiki_mcp import client
from plane_wiki_mcp.convert.md_to_html import markdown_to_html
from plane_wiki_mcp.convert.plane_html import InvalidAssetRef, image_refs
from plane_wiki_mcp.scope import resolve_scope

ACCESS = {"public": 0, "private": 1}


def _summary(page: Page) -> dict[str, Any]:
    return {"id": page.id, "name": page.name, "updated_at": page.updated_at}


def _to_html(markdown: str) -> str:
    try:
        return markdown_to_html(markdown)
    except InvalidAssetRef as exc:
        raise ToolError(f"{exc}. Use an asset id from page_read_md, or an external https URL.") from exc


def _check_images(html: str, existing: set[str]) -> None:
    """Refuse asset ids the page doesn't already embed: Plane assets belong to one page.

    Scans the HTML, not the markdown, so images written as raw HTML are checked too.
    """
    existing = {a.lower() for a in existing}
    unknown = [r.asset_id for r in image_refs(html) if r.asset_id and r.asset_id.lower() not in existing]
    if unknown:
        raise ToolError(
            f"Image asset(s) {', '.join(map(repr, unknown))} are not embedded in this page. "
            "Only keep plane-asset: images the page already has, or use an external https URL."
        )


def _same_time(a: str | None, b: str | None) -> bool:
    if a == b:
        return True
    try:
        return datetime.fromisoformat(str(a)) == datetime.fromisoformat(str(b))
    except ValueError:
        return False


def page_create_md(
    name: str,
    markdown: str,
    project: str | None = None,
    parent_id: str | None = None,
    collection_id: str | None = None,
    access: Literal["public", "private"] | None = None,
) -> dict[str, Any]:
    """Create a page from markdown, in the workspace wiki or a project.

    Nest it under parent_id, or (workspace pages only) file it in collection_id; not both.
    A page can't be moved after creation. Markdown follows page_read_md's conventions.
    External image URLs work; plane-asset: images can't be copied from other pages.
    Returns id, name and updated_at.
    """
    if parent_id and collection_id:
        raise ToolError("Pass parent_id or collection_id, not both: a child page sits under its parent.")
    html = _to_html(markdown)  # local checks first: no API call for a write that will be refused
    _check_images(html, existing=set())
    ctx = client.plane()
    scope = resolve_scope(ctx, project)
    if collection_id and scope.project_id is not None:
        raise ToolError("collection_id applies to workspace (wiki) pages only.")
    data = CreatePage(
        name=name,
        description_html=html,
        parent_id=parent_id or None,
        collection_id=collection_id or None,
        access=ACCESS[access] if access else None,
    )
    return _summary(scope.create_page(ctx, data))


def page_replace_md(
    page_id: str,
    markdown: str,
    expected_updated_at: str,
    name: str | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Replace a page's whole body with markdown (and its name, if given).

    expected_updated_at is the updated_at from your last page_read_md. If the page changed
    since, nothing is written: read it again and redo the edit. (Plane has no conditional
    write, so an edit landing in the moment between this check and the write can still be lost.)
    Locked and archived pages are refused. Returns id, name and the new updated_at.
    """
    html = _to_html(markdown)
    ctx = client.plane()
    scope = resolve_scope(ctx, project)
    page = scope.retrieve_page(ctx, page_id)
    if page.is_locked:
        raise ToolError(f"Page {page_id!r} is locked; unlock it in Plane first.")
    if page.archived_at:
        raise ToolError(f"Page {page_id!r} is archived; restore it in Plane first.")
    if not _same_time(page.updated_at, expected_updated_at):
        raise ToolError(
            f"Page {page_id!r} changed since you read it (updated_at is now {page.updated_at}, "
            f"you passed {expected_updated_at}). Nothing was written: read it again and redo the edit."
        )
    _check_images(html, existing={r.asset_id for r in image_refs(page.description_html) if r.asset_id})
    return _summary(scope.update_page(ctx, page_id, UpdatePage(name=name or None, description_html=html)))


def register(mcp: FastMCP) -> None:
    mcp.tool(page_create_md, annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False})
    mcp.tool(page_replace_md, annotations={"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True})
