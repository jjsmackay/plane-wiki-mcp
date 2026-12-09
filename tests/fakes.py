"""A small in-memory stand-in for the parts of PlaneClient the page tools use."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from plane.errors.errors import HttpError
from plane.models.pages import CreatePage, Page, UpdatePage

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20  # a PNG signature is all the upload checks look at


def page(id: str, name: str, **kw: Any) -> Page:
    return Page(id=id, name=name, updated_at=kw.pop("updated_at", "2026-12-01T00:00:00+10:00"), **kw)


def not_found(what: str) -> HttpError:
    return HttpError("not found", 404, {"detail": f"{what} not found."})


class FakePlane:
    """Holds the data; ``client()`` exposes it through PlaneClient-shaped namespaces."""

    def __init__(self) -> None:
        self.workspace_pages: list[Page] = []
        self.project_pages: dict[str, list[Page]] = {}
        self.projects: list[SimpleNamespace] = []
        self.collections: list[SimpleNamespace] = []
        self.assets: dict[str, SimpleNamespace] = {}
        self.asset_posts: list[tuple[str, Any]] = []  # (endpoint, body) for register / confirm calls
        self.register_error: HttpError | None = None
        self.calls: list[str] = []
        self.page_size: int | None = None  # force small API pages in tests
        self.writes: list[tuple[str, Any]] = []  # (call, CreatePage | UpdatePage)
        self.clock = 0

    def _tick(self) -> str:
        self.clock += 1
        return f"2026-12-09T00:00:{self.clock:02d}+10:00"

    def _create(self, pages: list[Page], name: str, data: CreatePage) -> Page:
        created = page(
            f"new-{self.clock}",
            data.name,
            description_html=data.description_html,
            parent_id=data.parent_id,
            collection_id=data.collection_id,
            updated_at=self._tick(),
        )
        pages.append(created)
        self.writes.append((name, data))
        return created

    def _update(self, pages: list[Page], name: str, page_id: str, data: UpdatePage) -> Page:
        current = self._find(pages, page_id)
        changes = data.model_dump(exclude_none=True)
        changes["updated_at"] = self._tick()
        updated = current.model_copy(update=changes)
        pages[pages.index(current)] = updated
        self.writes.append((name, data))
        return updated

    def _paginate(self, items: list[Any], params: Any) -> SimpleNamespace:
        size = self.page_size or params.per_page
        start = int(params.cursor or 0)
        more = start + size < len(items)
        return SimpleNamespace(
            results=items[start : start + size], next_page_results=more, next_cursor=str(start + size) if more else ""
        )

    def _find(self, pages: list[Page], page_id: str) -> Page:
        return next((p for p in pages if p.id == page_id), None) or _raise(not_found("Page"))

    def _register_asset(self, endpoint: str, data: Any) -> dict[str, Any]:
        self.calls.append(f"register_asset:{endpoint}")
        if self.register_error:
            raise self.register_error
        self.asset_posts.append((endpoint, data))
        asset_id = f"a{len(self.asset_posts):07d}-0000-4000-8000-000000000000"
        return {"asset_id": asset_id, "upload_data": {"url": "https://storage.test/", "fields": {"key": asset_id}}}

    def _log(self, name: str, result: Any) -> Any:
        self.calls.append(name)
        return result

    def client(self) -> SimpleNamespace:
        f = self
        return SimpleNamespace(
            pages=SimpleNamespace(
                list_workspace_pages=lambda slug, params: f._log(
                    "list_workspace_pages", f._paginate(f.workspace_pages, params)
                ),
                list_project_pages=lambda slug, pid, params: f._log(
                    f"list_project_pages:{pid}", f._paginate(f.project_pages.get(pid, []), params)
                ),
                retrieve_workspace_page=lambda slug, page_id: f._log(
                    f"retrieve_workspace_page:{page_id}", f._find(f.workspace_pages, page_id)
                ),
                retrieve_project_page=lambda slug, pid, page_id: f._log(
                    f"retrieve_project_page:{pid}:{page_id}", f._find(f.project_pages.get(pid, []), page_id)
                ),
                create_workspace_page=lambda slug, data: f._create(f.workspace_pages, "create_workspace_page", data),
                create_project_page=lambda slug, pid, data: f._create(
                    f.project_pages.setdefault(pid, []), f"create_project_page:{pid}", data
                ),
                update_workspace_page=lambda slug, page_id, data: f._update(
                    f.workspace_pages, f"update_workspace_page:{page_id}", page_id, data
                ),
                update_project_page=lambda slug, pid, page_id, data: f._update(
                    f.project_pages.get(pid, []), f"update_project_page:{pid}:{page_id}", page_id, data
                ),
            ),
            projects=SimpleNamespace(
                list=lambda slug, params=None: f._log("list_projects", f._paginate(f.projects, params))
            ),
            collections=SimpleNamespace(list=lambda slug: f._log("list_collections", f.collections)),
            workspaces=SimpleNamespace(
                get_asset=lambda slug, asset_id: f._log(
                    f"get_asset:{asset_id}", f.assets.get(asset_id) or _raise(not_found("Asset"))
                ),
                _post=f._register_asset,
                _patch=lambda endpoint, data: f._log(
                    f"confirm_asset:{endpoint}", f.asset_posts.append((endpoint, data))
                ),
            ),
        )


def _raise(exc: Exception) -> Any:
    raise exc
