from __future__ import annotations

import base64
from types import SimpleNamespace
from typing import Any

import pytest
import requests
from fastmcp.exceptions import ToolError

from plane_wiki_mcp import assets
from plane_wiki_mcp.tools import pages_read, pages_write
from tests.fakes import PNG, FakePlane, page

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


# page_image_upload

PNG_B64 = base64.b64encode(PNG).decode()


@pytest.fixture
def storage(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    stored: list[str] = []
    monkeypatch.setattr(
        assets.requests,
        "post",
        lambda url, data, files, timeout: stored.append(data["key"]) or SimpleNamespace(raise_for_status=lambda: None),
    )
    return stored


def _sections(fake: FakePlane) -> None:
    fake.workspace_pages[0] = fake.workspace_pages[0].model_copy(
        update={"description_html": "<h2>Intro</h2><p>a</p><h2>Shots</h2><p>b</p>"}
    )


def test_upload_appends_and_reads_back(fake: FakePlane, storage: list[str]) -> None:
    out = pages_write.page_image_upload("w1", READ_AT, data_base64=PNG_B64, name="shot")
    asset_id = out["asset_id"]
    assert storage == [asset_id]
    assert out["markdown"] == f"![](plane-asset:{asset_id})" and out["updated_at"] != READ_AT
    assert fake.asset_posts[0][1]["entity_identifier"] == "w1" and fake.asset_posts[0][1]["name"] == "shot.png"
    html = fake.workspace_pages[0].description_html
    assert html.endswith(f'<image-component src="{asset_id}"></image-component>')
    assert html.startswith(f'<p>old</p><image-component src="{ASSET}">')  # the rest of the page is untouched
    md = pages_read.page_read_md("w1")["markdown"]
    assert md.rstrip().endswith(out["markdown"])


def test_upload_from_url(fake: FakePlane, storage: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        assets,
        "fetch_validated_get",
        lambda url, max_bytes: SimpleNamespace(content=PNG, raise_for_status=lambda: None),
    )
    out = pages_write.page_image_upload("w1", READ_AT, url="https://cdn.test/diagram.png")
    assert fake.asset_posts[0][1]["name"] == "diagram.png" and storage == [out["asset_id"]]


def test_upload_refuses_private_url(fake: FakePlane, storage: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    def fetch(url: str, max_bytes: int) -> Any:
        raise ValueError("Hostname 'metadata' resolves to a private/reserved address (169.254.169.254)")

    monkeypatch.setattr(assets, "fetch_validated_get", fetch)
    with pytest.raises(ToolError, match="private"):
        pages_write.page_image_upload("w1", READ_AT, url="https://metadata/latest")
    assert fake.calls == [] and fake.writes == [] and storage == []


def test_upload_into_section(fake: FakePlane, storage: list[str]) -> None:
    _sections(fake)
    out = pages_write.page_image_upload("w1", READ_AT, data_base64=PNG_B64, section="intro")
    img = f'<image-component src="{out["asset_id"]}"></image-component>'
    assert fake.workspace_pages[0].description_html == f"<h2>Intro</h2><p>a</p>{img}<h2>Shots</h2><p>b</p>"


def test_upload_insert_before(fake: FakePlane, storage: list[str]) -> None:
    _sections(fake)
    out = pages_write.page_image_upload("w1", READ_AT, data_base64=PNG_B64, action="insert_before", section="Shots")
    assert f'<image-component src="{out["asset_id"]}"></image-component><h2>Shots</h2>' in (
        fake.workspace_pages[0].description_html
    )


def test_upload_kept_by_later_writes(fake: FakePlane, storage: list[str]) -> None:
    out = pages_write.page_image_upload("w1", READ_AT, data_base64=PNG_B64)
    pages_write.page_replace_md("w1", f"new body\n\n{out['markdown']}", out["updated_at"])
    assert out["asset_id"] in fake.workspace_pages[0].description_html


def test_upload_unknown_section_uploads_nothing(fake: FakePlane, storage: list[str]) -> None:
    _sections(fake)
    with pytest.raises(ToolError, match="Intro") as exc:
        pages_write.page_image_upload("w1", READ_AT, data_base64=PNG_B64, section="Nope")
    assert "Nothing was uploaded" in str(exc.value)
    assert fake.asset_posts == [] and storage == [] and fake.writes == []


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({}, "exactly one"),
        ({"data_base64": base64.b64encode(b"<svg/>").decode()}, "PNG, JPEG"),
        ({"data_base64": PNG_B64, "action": "insert_after"}, "needs a section"),
    ],
)
def test_upload_refuses_bad_input_before_any_call(fake: FakePlane, storage: list[str], kwargs, match: str) -> None:
    with pytest.raises(ToolError, match=match):
        pages_write.page_image_upload("w1", READ_AT, **kwargs)
    assert fake.calls == [] and storage == []


@pytest.mark.parametrize(
    ("page_id", "expected", "match"),
    [
        ("w1", "2026-01-01T00:00:00+10:00", "changed since"),
        ("locked", READ_AT, "locked"),
        ("gone", READ_AT, "archived"),
    ],
)
def test_upload_guard_uploads_nothing(
    fake: FakePlane, storage: list[str], page_id: str, expected: str, match: str
) -> None:
    with pytest.raises(ToolError, match=match):
        pages_write.page_image_upload(page_id, expected, data_base64=PNG_B64)
    assert fake.asset_posts == [] and storage == [] and fake.writes == []


def test_upload_project_page(fake: FakePlane, storage: list[str]) -> None:
    fake.project_pages["p1"] = [page("pp1", "Doc", description_html="<p>x</p>")]
    pages_write.page_image_upload("pp1", READ_AT, data_base64=PNG_B64, project="WIKI")
    assert fake.asset_posts[0][1]["project_id"] == "p1"
    assert fake.writes[0][0] == "update_project_page:p1:pp1"


def _during_upload(monkeypatch: pytest.MonkeyPatch, fake: FakePlane, **changes: Any) -> None:
    """Change page w1 while the image is in storage, as an editor or another agent would."""

    def post(url: str, data: Any, files: Any, timeout: int) -> Any:
        fake.workspace_pages[0] = fake.workspace_pages[0].model_copy(
            update={**changes, "updated_at": "2026-12-09T09:00:00+10:00"}
        )
        return SimpleNamespace(raise_for_status=lambda: None)

    monkeypatch.setattr(assets.requests, "post", post)


def test_upload_keeps_edits_saved_during_upload(fake: FakePlane, monkeypatch: pytest.MonkeyPatch) -> None:
    _during_upload(monkeypatch, fake, description_html="<p>edited meanwhile</p>")
    out = pages_write.page_image_upload("w1", READ_AT, data_base64=PNG_B64)
    html = fake.workspace_pages[0].description_html
    assert html == f'<p>edited meanwhile</p><image-component src="{out["asset_id"]}"></image-component>'


def test_upload_failed_write_names_the_asset(fake: FakePlane, monkeypatch: pytest.MonkeyPatch) -> None:
    _during_upload(monkeypatch, fake, is_locked=True)
    with pytest.raises(ToolError, match="locked") as exc:
        pages_write.page_image_upload("w1", READ_AT, data_base64=PNG_B64)
    assert "uploaded (asset a0000001-" in str(exc.value) and fake.writes == []


def test_upload_section_gone_after_upload_names_the_asset(fake: FakePlane, monkeypatch: pytest.MonkeyPatch) -> None:
    _sections(fake)
    _during_upload(monkeypatch, fake, description_html="<p>sections removed</p>")
    with pytest.raises(ToolError, match="uploaded \\(asset ") as exc:
        pages_write.page_image_upload("w1", READ_AT, data_base64=PNG_B64, section="Shots")
    assert "Nothing was uploaded" not in str(exc.value) and fake.writes == []


def test_upload_network_error_after_upload_names_the_asset(fake: FakePlane, storage: list[str], monkeypatch) -> None:
    def drop(*args: Any) -> Any:
        raise requests.ConnectionError("connection reset")

    monkeypatch.setattr(
        pages_write,
        "_writable_page",
        lambda ctx, scope, page_id, expected_updated_at: fake.workspace_pages[0] if expected_updated_at else drop(),
    )
    with pytest.raises(ToolError, match="connection reset") as exc:
        pages_write.page_image_upload("w1", READ_AT, data_base64=PNG_B64)
    assert f"asset {storage[0]}" in str(exc.value) and fake.writes == []


def test_upload_occurrence_refused_if_page_changed(fake: FakePlane, monkeypatch: pytest.MonkeyPatch) -> None:
    _sections(fake)
    _during_upload(monkeypatch, fake, description_html="<h2>Shots</h2><p>new</p><h2>Intro</h2><h2>Shots</h2>")
    with pytest.raises(ToolError, match="occurrence"):
        pages_write.page_image_upload("w1", READ_AT, data_base64=PNG_B64, section="Shots", occurrence=1)
    assert fake.writes == []
