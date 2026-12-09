from __future__ import annotations

from pathlib import Path

import pytest

from plane_wiki_mcp.convert.html_to_md import html_to_markdown
from plane_wiki_mcp.convert.md_to_html import markdown_to_html
from plane_wiki_mcp.convert.plane_html import InvalidAssetRef, parse

FIXTURES = Path(__file__).parent / "fixtures"
ASSET = "0b1f6d1e-6f0e-4f0a-9d63-2f3c1f6f2a11"


def h(markdown: str) -> str:
    return markdown_to_html(markdown)


def md(html: str) -> str:
    return html_to_markdown(html).markdown


def test_tight_list_items_hold_paragraphs() -> None:
    assert h("- a\n- b") == "<ul>\n<li>\n<p>a</p>\n</li>\n<li>\n<p>b</p>\n</li>\n</ul>\n"


def test_table_is_plane_shaped() -> None:
    out = h("| a |\n|:-:|\n| b |")
    assert out == "<table><tbody>\n<tr>\n<th><p>a</p></th>\n</tr>\n<tr>\n<td><p>b</p></td>\n</tr>\n</tbody></table>\n"


def test_task_list() -> None:
    soup = parse(h("- [x] done\n- [ ] todo"))
    ul = soup.find("ul")
    assert ul is not None and ul.get("data-type") == "taskList"
    items = ul.find_all("li", recursive=False)
    assert [li.get("data-checked") for li in items] == ["true", "false"]
    assert [li.get("data-type") for li in items] == ["taskItem", "taskItem"]
    assert items[0].find("input").has_attr("checked") and not items[1].find("input").has_attr("checked")
    assert [li.find("div").get_text(strip=True) for li in items] == ["done", "todo"]


def test_partly_marked_list_stays_bullets() -> None:
    out = h("- [x] done\n- plain")
    assert "taskList" not in out and "[x] done" in out


def test_callout() -> None:
    div = parse(h("> [!callout|emoji-unicode=💡|background=gray|icon-name=a%7Cb]\n>\n> body")).find("div")
    assert div is not None
    assert div.attrs == {
        "data-block-type": "callout-component",
        "data-emoji-unicode": "💡",
        "data-background": "gray",
        "data-icon-name": "a|b",
    }
    assert str(div.find("p")) == "<p>body</p>"


def test_callout_header_with_lazy_body() -> None:
    div = parse(h("> [!callout]\n> body")).find("div")
    assert div is not None and div.get_text(strip=True) == "body"


def test_plain_blockquote_untouched() -> None:
    assert h("> [!note]\n> x").startswith("<blockquote>")


def test_code_language() -> None:
    assert h("```python\nx = 1\n```") == '<pre><code class="language-python">x = 1\n</code></pre>\n'


def test_image_splits_paragraph() -> None:
    out = h(f"before ![](plane-asset:{ASSET}) after")
    assert out == f'<p>before</p>\n<image-component src="{ASSET}"></image-component><p>after</p>\n'


def test_image_alone_has_no_empty_paragraphs() -> None:
    assert (
        h("![alt](https://x.test/a.png)") == '<image-component src="https://x.test/a.png" alt="alt"></image-component>'
    )


def test_malformed_asset_ref_raises() -> None:
    with pytest.raises(InvalidAssetRef, match="nope"):
        h("![](plane-asset:nope)")


def test_raw_html_block_passes_through() -> None:
    raw = '<external-embed-component data-entity-name="figma" src="https://e.test/f">\n</external-embed-component>'
    assert raw in h(f"text\n\n{raw}\n\nmore")


def test_hard_break() -> None:
    assert h("a\\\nb") == "<p>a<br>b</p>\n"


@pytest.mark.parametrize("fixture", ["editor_sample.html", "editor_complex_table.html"])
def test_round_trip_is_stable(fixture: str) -> None:
    html = (FIXTURES / fixture).read_text()
    # Plane never puts an image inside a paragraph; the sample does, to test reading. Writing
    # makes it a block (see test_image_splits_paragraph), so leave it out of the round trip.
    inline_image = 'see <img src="https://img.example.com/x.png" alt="ext"> here'
    assert fixture != "editor_sample.html" or inline_image in html
    html = html.replace(inline_image, "")
    first = md(html)
    assert md(h(first)) == first


def test_markdown_round_trip_is_stable() -> None:
    text = (
        "# Title\n\nPara with **bold**, *em*, ~~s~~, `code` and [a link](https://x.test/).\\\nAfter break\n\n"
        "- one\n  - nested\n- two\n\n* [x] done\n* [ ] todo\n\n1. first\n2. second\n\n"
        "> [!callout|emoji-unicode=💡|background=gray]\n>\n> inside\n\n> plain quote\n\n"
        "| h1 | h2 |\n| --- | --- |\n| a | b |\n\n```sql\nselect 1\n```\n\n---\n\n"
        f"![](plane-asset:{ASSET})\n\n2 \\* 3\n\n\\# not a heading\n"
    )
    assert md(h(text)) == text


def round_trip(html: str) -> tuple[str, str]:
    first = md(html)
    return first, md(h(first))


def test_escaped_brackets_stay_text() -> None:
    first, second = round_trip("<ul><li><p>[ ] literal</p></li></ul>")
    assert first == "- \\[ \\] literal\n" and second == first
    assert "taskList" not in h(first)


@pytest.mark.parametrize(
    "html",
    [
        "<table><tbody><tr><td><pre><code>a\n\nb</code></pre></td></tr></tbody></table>",
        "<custom-x>a\n\n\nb</custom-x>",
        '<custom-x data-v="a\nb">t</custom-x>',
    ],
)
def test_raw_html_with_blank_lines_survives(html: str) -> None:
    first, second = round_trip(html)
    assert second == first
    assert "<p>" not in h(first)


def test_image_in_link_stays_inline() -> None:
    out = h("[![badge](https://x.test/a.png)](https://y.test/)")
    image = '<image-component src="https://x.test/a.png" alt="badge"></image-component>'
    assert out == f'<p><a href="https://y.test/">{image}</a></p>\n'


def test_image_in_emphasis_keeps_marks_balanced() -> None:
    out = h("**b ![](https://x.test/a.png) c**")
    assert out.count("<strong>") == out.count("</strong>") == 1


def test_image_in_heading_round_trips() -> None:
    first, second = round_trip('<h2>Title <img src="https://x.test/a.png"></h2>')
    assert second == first


def test_task_item_text_on_next_line() -> None:
    assert 'data-type="taskList"' in h("- [ ]\n  foo")


def test_uppercase_asset_src_round_trips() -> None:
    first, second = round_trip(f'<image-component src="{ASSET.upper()}"></image-component>')
    assert first == f"![](plane-asset:{ASSET})\n" and second == first


@pytest.mark.parametrize("html", ["<style>a{}\n\nb{}</style>", "<div><!-- x\n\ny --><p>t</p></div>"])
def test_raw_text_and_comments_not_entity_escaped(html: str) -> None:
    assert "&#10;" not in md(html)


@pytest.mark.parametrize("wrapper", ["u", 'span style="color:red"'])
def test_image_in_raw_inline_wrapper_stays_inline(wrapper: str) -> None:
    name = wrapper.split()[0]
    first, second = round_trip(f'<p><{wrapper}>x <img src="https://x.test/a.png"> y</{name}></p>')
    assert second == first


@pytest.mark.parametrize(
    "inner",
    ['<img src="https://x.test/a.png" alt="a|b">', '<a href="http://x.test/a|b">l</a>', '<span style="a|b">s</span>'],
)
def test_pipes_in_cell_content_are_escaped(inner: str) -> None:
    row = f"<tr><td><p>{inner}</p></td><td><p>z</p></td></tr>"
    html = f"<table><tbody><tr><th><p>h</p></th><th><p>i</p></th></tr>{row}</tbody></table>"
    first, second = round_trip(html)
    assert h(first).count("<td>") == 2
    # markdown-it percent-encodes "|" in link destinations (an equivalent URL); else identical.
    assert second.replace("%7C", "\\|") == first


def test_pipe_in_code_in_table_cell() -> None:
    html = "<table><tbody><tr><th><p>h</p></th></tr><tr><td><p><code>x|y</code></p></td></tr></tbody></table>"
    first, second = round_trip(html)
    assert "<code>x|y</code>" in h(first) and second == first


@pytest.mark.parametrize(
    "html",
    [
        "<ul><li><p>a</p></li></ul><ul></ul><ul><li><p>c</p></li></ul>",
        '<ul><li><p>a</p></li></ul><div class="x"><ul><li><p>b</p></li></ul></div>',
    ],
)
def test_adjacent_lists_stay_apart(html: str) -> None:
    first, second = round_trip(html)
    assert second == first
    assert h(first).count("<ul>") == 2


def test_asset_id_case_is_normalised() -> None:
    assert f'src="{ASSET}"' in h(f"![](plane-asset:{ASSET.upper()})")


def test_alt_keeps_code_text() -> None:
    assert 'alt="a b c"' in h("![a *b* `c`](https://x.test/a.png)")
