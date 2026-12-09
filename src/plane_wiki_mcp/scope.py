"""Where page tools act: the workspace wiki or one project's pages.

``Scope`` owns the workspace-vs-project routing of page API calls, so tools
never branch on it themselves.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastmcp.exceptions import ToolError
from plane.models.pages import CreatePage, Page, UpdatePage
from plane.models.query_params import PaginatedQueryParams
from plane_mcp.client import PlaneClientContext

from plane_wiki_mcp.convert.plane_html import UUID_RE
from plane_wiki_mcp.errors import call

PER_PAGE = 100


def walk_pages(fetch: Callable[[PaginatedQueryParams], Any]) -> list[Any]:
    """Every result of a cursor-paginated list endpoint."""
    results: list[Any] = []
    cursor: str | None = None
    while True:
        response = fetch(PaginatedQueryParams.model_validate({"per_page": PER_PAGE, "cursor": cursor}))
        results.extend(response.results)
        if not response.next_page_results or not response.next_cursor:
            return results
        cursor = response.next_cursor


@dataclass(frozen=True)
class Scope:
    project_id: str | None = None
    project_identifier: str | None = None

    def describe(self) -> dict[str, Any]:
        if self.project_id is None:
            return {"type": "workspace"}
        return {"type": "project", "id": self.project_id, "identifier": self.project_identifier}

    def _route(self, ctx: PlaneClientContext, workspace_method: str, project_method: str) -> Callable[..., Any]:
        """The SDK page method for this scope, with workspace (and project) already bound."""
        pages = ctx.client.pages
        if self.project_id is None:
            fn = getattr(pages, workspace_method)
            return lambda *args: fn(ctx.workspace_slug, *args)
        fn = getattr(pages, project_method)
        project_id = self.project_id
        return lambda *args: fn(ctx.workspace_slug, project_id, *args)

    def list_pages(self, ctx: PlaneClientContext) -> list[Page]:
        fetch = self._route(ctx, "list_workspace_pages", "list_project_pages")
        return call("list pages", lambda: walk_pages(fetch))

    def retrieve_page(self, ctx: PlaneClientContext, page_id: str) -> Page:
        retrieve = self._route(ctx, "retrieve_workspace_page", "retrieve_project_page")
        return call("read page", lambda: retrieve(page_id))

    def create_page(self, ctx: PlaneClientContext, data: CreatePage) -> Page:
        create = self._route(ctx, "create_workspace_page", "create_project_page")
        return call("create page", lambda: create(data))

    def update_page(self, ctx: PlaneClientContext, page_id: str, data: UpdatePage) -> Page:
        update = self._route(ctx, "update_workspace_page", "update_project_page")
        return call("update page", lambda: update(page_id, data))


def resolve_scope(ctx: PlaneClientContext, project: str | None) -> Scope:
    """Workspace scope when ``project`` is empty; otherwise the project named by id, identifier or name."""
    if not project or not project.strip():
        return Scope()
    wanted = project.strip()
    if UUID_RE.match(wanted):
        return Scope(project_id=wanted)
    projects = call(
        "list projects", lambda: walk_pages(lambda p: ctx.client.projects.list(ctx.workspace_slug, params=p))
    )
    by_identifier = [p for p in projects if (p.identifier or "").lower() == wanted.lower()]
    matches = by_identifier or [p for p in projects if (p.name or "").lower() == wanted.lower()]
    if len(matches) == 1:
        return Scope(project_id=matches[0].id, project_identifier=matches[0].identifier)
    if not matches:
        raise ToolError(f"No project matches {wanted!r}. Pass a project id, identifier or exact name.")
    names = ", ".join(f"{p.name} ({p.identifier})" for p in matches)
    raise ToolError(f"{wanted!r} matches several projects: {names}. Pass the identifier instead.")
