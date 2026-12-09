"""page_create_md, page_replace_md, page_patch_md, page_image_upload."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from plane.models.pages import CreatePage, Page, UpdatePage
from plane_mcp.client import PlaneClientContext

from plane_wiki_mcp import client
from plane_wiki_mcp.assets import load_image, upload_page_image
from plane_wiki_mcp.convert.md_to_html import markdown_to_html
from plane_wiki_mcp.convert.plane_html import ImageRef, InvalidAssetRef, image_refs
from plane_wiki_mcp.convert.sections import Action, Placement, SectionError, check_args, splice
from plane_wiki_mcp.scope import Scope, resolve_scope

ACCESS = {"public": 0, "private": 1}
_PLACEHOLDER = "00000000-0000-0000-0000-000000000000"  # stands in for the asset id in the dry-run splice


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
    since, nothing is written: read it again and redo the edit. The guard sees only saved edits:
    Plane's editor saves every few seconds, and the write replaces what an open editor shows, so
    someone typing in the page right now can lose their last few seconds of typing. If the page is
    open, updated_at moves again just after the write; read the page before writing it again.
    Locked and archived pages are refused. Returns id, name and the new updated_at.
    """
    html = _to_html(markdown)
    ctx = client.plane()
    scope = resolve_scope(ctx, project)
    page = _writable_page(ctx, scope, page_id, expected_updated_at)
    return _write(ctx, scope, page_id, page, html, added=html, name=name)


def page_patch_md(
    page_id: str,
    expected_updated_at: str,
    action: Action,
    markdown: str = "",
    section: str | None = None,
    occurrence: int | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Edit one section of a page, found by its heading text, without resending the rest.

    A section is a top-level heading plus everything up to the next heading of the same or a
    higher level (subsections included). Actions:
      replace: the section's body becomes markdown; the heading stays.
      append / prepend: markdown goes at the end / start of the section.
      insert_before / insert_after: markdown goes just before the heading / after the section.
      delete: the heading and its body are removed (pass no markdown).
    Without a section, only append and prepend apply, to the whole page; use page_replace_md
    to replace a whole page. section is the heading's plain text (no markdown syntax), matched
    exactly, then ignoring case only if nothing matches exactly; if several match, occurrence
    (1-based) picks among those matches. The rest of the page is written back as
    Plane stored it. expected_updated_at and the open-editor caveat work as in page_replace_md.
    Returns id, name and the new updated_at.
    """
    section = (section or "").strip() or None
    new_html = _to_html(markdown)
    try:
        check_args(action, section, bool(new_html.strip()))
    except SectionError as exc:
        hint = " Use page_replace_md to replace a whole page." if action == "replace" and section is None else ""
        raise ToolError(f"{exc}{hint}") from exc
    ctx = client.plane()
    scope = resolve_scope(ctx, project)
    page = _writable_page(ctx, scope, page_id, expected_updated_at)
    try:
        html = splice(page.description_html, action, new_html, section=section, occurrence=occurrence)
    except SectionError as exc:
        raise ToolError(f"{exc} Nothing was written.") from exc
    return _write(ctx, scope, page_id, page, html, added=new_html)


def page_image_upload(
    page_id: str,
    expected_updated_at: str,
    url: str | None = None,
    data_base64: str | None = None,
    name: str | None = None,
    action: Placement = "append",
    section: str | None = None,
    occurrence: int | None = None,
    project: str | None = None,
) -> dict[str, Any]:
    """Upload an image to a page and embed it in the page body, in one call.

    The image comes from url (https; fetched by the server) or data_base64, not both. PNG, JPEG,
    GIF and WEBP up to 5 MB; the type is read from the file itself. name is the file name Plane
    shows (optional). Placement works as in page_patch_md: append (the default) or prepend to
    section, or to the whole page if no section is given, or insert_before / insert_after a
    section. Nothing is uploaded if the page has changed, is locked or archived, or the section
    isn't found. expected_updated_at and the open-editor caveat work as in page_replace_md; edits
    saved while the image uploads are kept, since the image is spliced into the page as it is then.
    Returns the page's id, name and new updated_at, plus asset_id and markdown, the
    ![](plane-asset:<asset-id>) reference that later page_replace_md and page_patch_md calls
    can keep.
    """
    section = (section or "").strip() or None
    try:
        check_args(action, section, has_content=True)
    except SectionError as exc:
        raise ToolError(str(exc)) from exc
    image = load_image(url, data_base64, name)  # local checks, then the fetch, all before the page read
    ctx = client.plane()
    scope = resolve_scope(ctx, project)
    page = _writable_page(ctx, scope, page_id, expected_updated_at)

    def place(html: str | None, asset_id: str) -> str:
        return splice(html, action, _to_html(_image_md(asset_id)), section=section, occurrence=occurrence)

    try:
        place(page.description_html, _PLACEHOLDER)  # refuse a bad placement before uploading anything
    except SectionError as exc:
        raise ToolError(f"{exc} Nothing was uploaded or written.") from exc
    asset_id = upload_page_image(ctx, page_id, scope.project_id, image)
    markdown = _image_md(asset_id)
    try:
        # The upload takes a while: splice into the body as it is now, so edits made meanwhile are kept.
        current = _writable_page(ctx, scope, page_id, expected_updated_at=None)
        if occurrence is not None and not _same_time(current.updated_at, page.updated_at):
            raise ToolError(f"Page {page_id!r} changed during the upload, so occurrence may now pick another heading.")
        html = place(current.description_html, asset_id)
        summary = _write(ctx, scope, page_id, current, html, added=_to_html(markdown), uploaded={asset_id})
    except Exception as exc:  # anything after the upload: say the asset exists but isn't on the page
        raise ToolError(
            f"{exc} The page was not changed. The image was uploaded (asset {asset_id}) but isn't embedded, "
            "so other write tools can't use it; read the page again and call page_image_upload again."
        ) from exc
    return {**summary, "asset_id": asset_id, "markdown": markdown}


def _image_md(asset_id: str) -> str:
    return f"![]({ImageRef(asset_id).markdown_url})"


def _writable_page(ctx: PlaneClientContext, scope: Scope, page_id: str, expected_updated_at: str | None) -> Page:
    """Re-read the page and refuse it if it's locked, archived or (unless expected_updated_at is None)
    changed since the caller read it."""
    page = scope.retrieve_page(ctx, page_id)
    if page.is_locked:
        raise ToolError(f"Page {page_id!r} is locked; unlock it in Plane first.")
    if page.archived_at:
        raise ToolError(f"Page {page_id!r} is archived; restore it in Plane first.")
    if expected_updated_at is not None and not _same_time(page.updated_at, expected_updated_at):
        raise ToolError(
            f"Page {page_id!r} changed since you read it (updated_at is now {page.updated_at}, "
            f"you passed {expected_updated_at}). Nothing was written: read it again and redo the edit."
        )
    return page


def _write(
    ctx: PlaneClientContext,
    scope: Scope,
    page_id: str,
    page: Page,
    html: str,
    added: str,
    name: str | None = None,
    uploaded: set[str] | frozenset[str] = frozenset(),
) -> dict[str, Any]:
    """Write html as the page body; added is the part that came from the caller, checked for foreign images.

    uploaded holds asset ids this call has just bound to the page, which added may embed too.
    """
    existing = {r.asset_id for r in image_refs(page.description_html) if r.asset_id} | uploaded
    _check_images(added, existing=existing)
    return _summary(scope.update_page(ctx, page_id, UpdatePage(name=name or None, description_html=html)))


def register(mcp: FastMCP) -> None:
    mcp.tool(page_create_md, annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False})
    mcp.tool(page_replace_md, annotations={"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True})
    mcp.tool(page_patch_md, annotations={"readOnlyHint": False, "destructiveHint": True, "idempotentHint": False})
    mcp.tool(page_image_upload, annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False})
