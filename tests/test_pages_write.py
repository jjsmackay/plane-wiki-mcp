from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastmcp.exceptions import ToolError

from plane_wiki_mcp.tools import pages_write
from tests.fakes import FakePlane, page

ASSET = "0b1f6d1e-6f0e-4f0a-9d63-2f3c1f6f2a11"
OTHER = "9c2a7e44-1d55-4b0e-8a31-5e6d7f8a9b00"
READ_AT = "2026-12-01T00:00:00+10:00"


@pytest.fixture
def fake(fake_client) -> FakePlane:
    f = FakePlane()
    f.projects = [SimpleNamespace(id="p1", identifier="WIKI", name="Wiki project")]
    f.workspace_pages = [
        page("w1", "Home", description_html=f'<p>old</p><image-component src="{ASSET}"></image-component>'),
        page("locked", "Locked", is_locked=True),
        page("gone", "Gone", archived_at="2026-11-01T00:00:00+10:00"),
    ]
    fake_client(f.client())
    return f


def test_create_workspace_page(fake: FakePlane) -> None:
    out = pages_write.page_create_md("New", "# Hi\n\n- [x] done", parent_id="w1", access="private")
    assert out["name"] == "New" and out["updated_at"]
    call, data = fake.writes[0]
    assert call == "create_workspace_page"
    assert data.parent_id == "w1" and data.access == 1 and data.collection_id is None
    assert data.description_html.startswith("<h1>Hi</h1>") and 'data-type="taskList"' in data.description_html


def test_create_project_page(fake: FakePlane) -> None:
    pages_write.page_create_md("P", "text", project="WIKI")
    assert fake.writes[0][0] == "create_project_page:p1"


def test_create_refuses_parent_and_collection(fake: FakePlane) -> None:
    with pytest.raises(ToolError, match="not both"):
        pages_write.page_create_md("X", "x", parent_id="w1", collection_id="c1")
    assert fake.writes == [] and fake.calls == []


def test_create_refuses_collection_for_project(fake: FakePlane) -> None:
    with pytest.raises(ToolError, match="workspace"):
        pages_write.page_create_md("X", "x", project="WIKI", collection_id="c1")
    assert fake.writes == []


def test_create_refuses_asset_images(fake: FakePlane) -> None:
    with pytest.raises(ToolError, match=ASSET):
        pages_write.page_create_md("X", f"![](plane-asset:{ASSET})", project="WIKI")
    assert fake.writes == [] and fake.calls == []  # refused before any API call


def test_create_allows_external_images(fake: FakePlane) -> None:
    pages_write.page_create_md("X", "![](https://x.test/a.png)")
    assert 'src="https://x.test/a.png"' in fake.writes[0][1].description_html


def test_replace(fake: FakePlane) -> None:
    out = pages_write.page_replace_md("w1", f"new body\n\n![](plane-asset:{ASSET})", READ_AT, name="Home 2")
    call, data = fake.writes[0]
    assert call == "update_workspace_page:w1"
    assert data.name == "Home 2" and data.description_html.startswith("<p>new body</p>")
    assert out["updated_at"] != READ_AT and out["name"] == "Home 2"


def test_replace_accepts_equivalent_timestamp(fake: FakePlane) -> None:
    pages_write.page_replace_md("w1", "x", "2026-11-30T14:00:00Z")
    assert len(fake.writes) == 1


WRITES = {
    "replace": lambda page_id, text: pages_write.page_replace_md(page_id, text, READ_AT),
    "patch": lambda page_id, text: pages_write.page_patch_md(page_id, READ_AT, "append", text),
}


@pytest.mark.parametrize("write", WRITES.values(), ids=WRITES.keys())
def test_write_refuses_stale(fake: FakePlane, write) -> None:
    write("w1", "first")
    with pytest.raises(ToolError, match="changed since you read it") as exc:
        write("w1", "second")
    assert fake.workspace_pages[0].updated_at in str(exc.value)
    assert len(fake.writes) == 1


@pytest.mark.parametrize("write", WRITES.values(), ids=WRITES.keys())
@pytest.mark.parametrize(("page_id", "reason"), [("locked", "locked"), ("gone", "archived")])
def test_write_refuses_locked_and_archived(fake: FakePlane, write, page_id: str, reason: str) -> None:
    with pytest.raises(ToolError, match=reason):
        write(page_id, "x")
    assert fake.writes == []


@pytest.mark.parametrize(("ref", "error"), [(f"plane-asset:{OTHER}", "not embedded"), ("plane-asset:x", "asset-id")])
def test_replace_refuses_foreign_and_malformed_assets(fake: FakePlane, ref: str, error: str) -> None:
    with pytest.raises(ToolError, match=error):
        pages_write.page_replace_md("w1", f"![]({ref})", READ_AT)
    assert fake.writes == []


def test_replace_refuses_foreign_asset_in_raw_html(fake: FakePlane) -> None:
    with pytest.raises(ToolError, match=OTHER):
        pages_write.page_replace_md("w1", f'<image-component src="{OTHER}"></image-component>', READ_AT)


def test_replace_missing_page(fake: FakePlane) -> None:
    with pytest.raises(ToolError, match="HTTP 404"):
        pages_write.page_replace_md("nope", "x", READ_AT)


def test_replace_keeps_own_asset_in_other_case(fake: FakePlane) -> None:
    pages_write.page_replace_md("w1", f"![](plane-asset:{ASSET.upper()})", READ_AT)
    assert f'src="{ASSET}"' in fake.writes[0][1].description_html


IMAGE = f'<image-component src="{ASSET}"></image-component>'
SECTIONED = f'<h2>A</h2><p>a</p><h2>B</h2><p class="editor-paragraph-block">b</p>{IMAGE}'


@pytest.fixture
def sectioned(fake: FakePlane) -> FakePlane:
    fake.workspace_pages.append(page("s1", "Sections", description_html=SECTIONED))
    return fake


def test_patch_replace_keeps_the_rest_as_stored(sectioned: FakePlane) -> None:
    out = pages_write.page_patch_md("s1", READ_AT, "replace", "new **a**", section="A")
    call, data = sectioned.writes[0]
    assert call == "update_workspace_page:s1"
    assert data.description_html == SECTIONED.replace("<p>a</p>", "<p>new <strong>a</strong></p>")
    assert out["updated_at"] != READ_AT and data.name is None


def test_patch_whole_page_append(sectioned: FakePlane) -> None:
    pages_write.page_patch_md("s1", READ_AT, "append", "## C\n\nc")
    assert sectioned.writes[0][1].description_html == SECTIONED + "<h2>C</h2><p>c</p>"


def test_patch_delete(sectioned: FakePlane) -> None:
    pages_write.page_patch_md("s1", READ_AT, "delete", section="a")
    assert sectioned.writes[0][1].description_html == SECTIONED.removeprefix("<h2>A</h2><p>a</p>")


@pytest.mark.parametrize(
    ("kwargs", "error"),
    [
        ({"action": "delete", "markdown": "x", "section": "A"}, "takes no markdown"),
        ({"action": "replace", "markdown": " ", "section": "A"}, "needs markdown"),
        ({"action": "replace", "markdown": "x"}, "page_replace_md"),
        ({"action": "insert_after", "markdown": "x"}, "needs a section"),
        ({"action": "append", "markdown": "[a]: https://x.test", "section": "A"}, "needs markdown"),
    ],
)
def test_patch_argument_checks_before_any_call(sectioned: FakePlane, kwargs: dict, error: str) -> None:
    with pytest.raises(ToolError, match=error):
        pages_write.page_patch_md("s1", READ_AT, **kwargs)
    assert sectioned.calls == [] and sectioned.writes == []


def test_patch_unknown_section_writes_nothing(sectioned: FakePlane) -> None:
    with pytest.raises(ToolError, match=r"Headings on this page: 'A', 'B'\. Nothing was written"):
        pages_write.page_patch_md("s1", READ_AT, "replace", "x", section="Z")
    assert sectioned.writes == []


def test_patch_ambiguous_section(sectioned: FakePlane) -> None:
    sectioned.workspace_pages.append(page("s2", "Dup", description_html="<h2>N</h2><p>1</p><h2>N</h2><p>2</p>"))
    with pytest.raises(ToolError, match="2 headings match"):
        pages_write.page_patch_md("s2", READ_AT, "replace", "x", section="N")
    pages_write.page_patch_md("s2", READ_AT, "replace", "x", section="N", occurrence=2)
    assert sectioned.writes[0][1].description_html == "<h2>N</h2><p>1</p><h2>N</h2><p>x</p>"


def test_patch_images(sectioned: FakePlane) -> None:
    with pytest.raises(ToolError, match=OTHER):
        pages_write.page_patch_md("s1", READ_AT, "append", f"![](plane-asset:{OTHER})", section="A")
    pages_write.page_patch_md("s1", READ_AT, "append", f"![](plane-asset:{ASSET})", section="A")
    assert sectioned.writes[0][1].description_html.count(ASSET) == 2


def test_patch_empty_section_means_whole_page(sectioned: FakePlane) -> None:
    pages_write.page_patch_md("s1", READ_AT, "append", "z", section=" ")
    assert sectioned.writes[0][1].description_html == SECTIONED + "<p>z</p>"
