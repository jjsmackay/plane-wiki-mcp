from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastmcp.exceptions import ToolError
from fastmcp.utilities.types import Image

from plane_wiki_mcp.tools import pages_read
from tests.fakes import FakePlane, page

ASSET = "0b1f6d1e-6f0e-4f0a-9d63-2f3c1f6f2a11"
OTHER = "9c2a7e44-1d55-4b0e-8a31-5e6d7f8a9b00"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


@pytest.fixture
def fake(fake_client) -> FakePlane:
    f = FakePlane()
    f.collections = [SimpleNamespace(id="c-hb", name="Handbook"), SimpleNamespace(id="c-ap", name="Appendix")]
    f.projects = [SimpleNamespace(id="p1", identifier="WIKI", name="Wiki project")]
    fake_client(f.client())
    return f


def names(nodes):
    return [n["name"] for n in nodes]


def test_tree_nests_and_groups(fake: FakePlane) -> None:
    fake.workspace_pages = [
        page("a", "Alpha", collection_id="c-hb"),
        page("b", "beta", collection_id="c-hb", parent_id="a"),
        page("z", "Zed", collection_id="c-ap"),
        page("u", "Loose"),
    ]
    tree = pages_read.page_tree()
    assert tree["scope"] == {"type": "workspace"}
    groups = [(g["collection"], names(g["pages"])) for g in tree["groups"]]
    assert groups == [
        ({"id": "c-ap", "name": "Appendix"}, ["Zed"]),
        ({"id": "c-hb", "name": "Handbook"}, ["Alpha"]),
        (None, ["Loose"]),
    ]
    alpha = tree["groups"][1]["pages"][0]
    assert names(alpha["children"]) == ["beta"]
    assert set(alpha) == {"id", "name", "updated_at", "children"}


def test_tree_orphans_surface_and_archived_hidden(fake: FakePlane) -> None:
    fake.workspace_pages = [
        page("old", "Old", archived_at="2026-11-01T00:00:00Z"),
        page("kid", "Kid", parent_id="old"),
        page("lost", "Lost", parent_id="not-in-scope"),
    ]
    tree = pages_read.page_tree()
    assert names(tree["groups"][0]["pages"]) == ["Kid", "Lost"]


def test_tree_include_archived(fake: FakePlane) -> None:
    fake.workspace_pages = [page("old", "Old", archived_at="2026-11-01T00:00:00Z"), page("kid", "Kid", parent_id="old")]
    (group,) = pages_read.page_tree(include_archived=True)["groups"]
    (old,) = group["pages"]
    assert old["archived"] is True and names(old["children"]) == ["Kid"]


def test_tree_fetches_every_api_page(fake: FakePlane) -> None:
    fake.page_size = 2
    fake.workspace_pages = [page(str(i), f"p{i}") for i in range(5)]
    (group,) = pages_read.page_tree()["groups"]
    assert len(group["pages"]) == 5


def test_tree_project_scope(fake: FakePlane) -> None:
    fake.project_pages["p1"] = [page("x", "X")]
    tree = pages_read.page_tree(project="WIKI")
    assert tree["scope"] == {"type": "project", "id": "p1", "identifier": "WIKI"}
    assert tree["groups"] == [
        {
            "collection": None,
            "pages": [{"id": "x", "name": "X", "updated_at": "2026-12-01T00:00:00+10:00", "children": []}],
        }
    ]
    assert "list_collections" not in fake.calls


def test_tree_unknown_collection_named_none(fake: FakePlane) -> None:
    fake.workspace_pages = [page("p", "P", collection_id="c-private")]
    (group,) = pages_read.page_tree()["groups"]
    assert group["collection"] == {"id": "c-private", "name": None}


HTML = f'<h1>T</h1><p>body</p><image-component src="{ASSET}"></image-component><p><img src="https://x.test/a.png"></p>'


def test_read_md(fake: FakePlane) -> None:
    fake.workspace_pages = [
        page("pg", "Page", description_html=HTML, parent_id="par", collection_id="c-hb", is_locked=True)
    ]
    out = pages_read.page_read_md("pg")
    assert out == {
        "id": "pg",
        "name": "Page",
        "parent_id": "par",
        "collection_id": "c-hb",
        "updated_at": "2026-12-01T00:00:00+10:00",
        "is_locked": True,
        "archived": False,
        "images": [{"asset_id": ASSET}, {"url": "https://x.test/a.png"}],
        "markdown": f"# T\n\nbody\n\n![](plane-asset:{ASSET})\n\n![](https://x.test/a.png)\n",
    }


def test_read_md_project_page(fake: FakePlane) -> None:
    fake.project_pages["p1"] = [page("pg", "P", description_html="<p>x</p>")]
    assert pages_read.page_read_md("pg", project="WIKI")["markdown"] == "x\n"
    assert "retrieve_project_page:p1:pg" in fake.calls


def test_read_md_not_found(fake: FakePlane) -> None:
    with pytest.raises(ToolError, match="HTTP 404"):
        pages_read.page_read_md("missing")


@pytest.fixture
def image_page(fake: FakePlane, monkeypatch: pytest.MonkeyPatch) -> FakePlane:
    fake.workspace_pages = [page("pg", "P", description_html=HTML)]
    fake.assets[ASSET] = SimpleNamespace(
        asset_url="https://s3.test/signed", asset_name="shot.png", asset_type="image/png"
    )
    monkeypatch.setattr(pages_read, "_download", lambda url, name: PNG)
    return fake


def test_image_inline(image_page: FakePlane) -> None:
    img = pages_read.page_image_read("pg", ASSET)
    assert isinstance(img, Image) and img.data == PNG


def test_image_as_url(image_page: FakePlane, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pages_read, "_download", lambda *a: pytest.fail("must not download"))
    out = pages_read.page_image_read("pg", ASSET, as_url=True)
    assert out == {"asset_id": ASSET, "url": "https://s3.test/signed", "name": "shot.png", "content_type": "image/png"}


def test_image_not_in_page(image_page: FakePlane) -> None:
    with pytest.raises(ToolError, match="not an image in page"):
        pages_read.page_image_read("pg", OTHER)
    assert not any(c.startswith("get_asset") for c in image_page.calls)


def test_image_unsupported_type(image_page: FakePlane) -> None:
    image_page.assets[ASSET] = SimpleNamespace(
        asset_url="https://s3.test/s", asset_name="a.svg", asset_type="image/svg+xml"
    )
    with pytest.raises(ToolError, match="as_url"):
        pages_read.page_image_read("pg", ASSET)


def test_image_oversize(image_page: FakePlane, monkeypatch: pytest.MonkeyPatch) -> None:
    def too_big(url, name):
        raise ValueError(f"{name!r} exceeds the 5 MB image limit.")

    monkeypatch.setattr(pages_read, "_download", too_big)
    with pytest.raises(ToolError, match="exceeds.*as_url"):
        pages_read.page_image_read("pg", ASSET)
