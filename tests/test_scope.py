from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastmcp.exceptions import ToolError
from plane_mcp.client import PlaneClientContext

from plane_wiki_mcp.scope import Scope, resolve_scope
from tests.fakes import FakePlane, page

UUID = "11111111-2222-3333-4444-555555555555"


@pytest.fixture
def fake() -> FakePlane:
    f = FakePlane()
    f.projects = [
        SimpleNamespace(id="p1", identifier="WIKI", name="Handbook"),
        SimpleNamespace(id="p2", identifier="OPS", name="Shared"),
        SimpleNamespace(id="p3", identifier="ENG", name="Shared"),
    ]
    return f


def ctx(fake: FakePlane) -> PlaneClientContext:
    return PlaneClientContext(client=fake.client(), workspace_slug="acme")


def test_workspace_scope_without_project(fake: FakePlane) -> None:
    assert resolve_scope(ctx(fake), None) == Scope()
    assert resolve_scope(ctx(fake), "  ") == Scope()
    assert fake.calls == []


def test_uuid_passes_through(fake: FakePlane) -> None:
    assert resolve_scope(ctx(fake), UUID) == Scope(project_id=UUID)
    assert fake.calls == []


def test_identifier_case_insensitive(fake: FakePlane) -> None:
    assert resolve_scope(ctx(fake), "wiki") == Scope(project_id="p1", project_identifier="WIKI")


def test_name(fake: FakePlane) -> None:
    assert resolve_scope(ctx(fake), "handbook").project_id == "p1"


def test_projects_on_later_api_pages_are_found(fake: FakePlane) -> None:
    fake.page_size = 1
    assert resolve_scope(ctx(fake), "ENG").project_id == "p3"


def test_ambiguous_name(fake: FakePlane) -> None:
    with pytest.raises(ToolError, match=r"Shared \(OPS\), Shared \(ENG\)"):
        resolve_scope(ctx(fake), "Shared")
    assert fake.calls == ["list_projects"]


def test_unknown(fake: FakePlane) -> None:
    with pytest.raises(ToolError, match="No project matches"):
        resolve_scope(ctx(fake), "nope")


def test_list_pages_follows_cursor(fake: FakePlane) -> None:
    fake.page_size = 2
    fake.workspace_pages = [page(str(i), f"p{i}") for i in range(5)]
    assert [p.id for p in Scope().list_pages(ctx(fake))] == ["0", "1", "2", "3", "4"]
    assert fake.calls.count("list_workspace_pages") == 3
