from __future__ import annotations

from pathlib import Path

import pytest
from markdown_it import MarkdownIt

from plane_wiki_mcp.convert.html_to_md import html_to_markdown
from plane_wiki_mcp.convert.plane_html import ImageRef, image_refs

FIXTURES = Path(__file__).parent / "fixtures"
ASSET = "0b1f6d1e-6f0e-4f0a-9d63-2f3c1f6f2a11"


@pytest.fixture(scope="module")
def sample() -> str:
    return html_to_markdown((FIXTURES / "editor_sample.html").read_text()).markdown


def md(html: str) -> str:
    return html_to_markdown(html).markdown


def test_heading_with_emoji(sample: str) -> None:
    assert sample.startswith("## 🏢 About\n")


def test_marks_links_and_break(sample: str) -> None:
    assert "Plain **bold** *italic* ~~gone~~ `x = 1` [link](https://example.com/a)\\\nnext line" in sample


def test_empty_paragraphs_dropped() -> None:
    assert md("<p>a</p><p></p><p>b</p>") == "a\n\nb\n"


def test_nested_list(sample: str) -> None:
    assert "- one\n  1. one-a\n  2. one-b\n- two" in sample


def test_ordered_list_start() -> None:
    assert md('<ol start="3"><li><p>c</p></li><li><p>d</p></li></ol>') == "3. c\n4. d\n"


def test_list_item_with_two_paragraphs() -> None:
    assert md("<ul><li><p>a</p><p>b</p></li></ul>") == "- a\n\n  b\n"


def test_task_list(sample: str) -> None:
    # Follows a bullet list, so it switches marker to stay a separate list.
    assert "- two\n\n* [x] done\n* [ ] todo" in sample


def test_three_adjacent_lists_alternate() -> None:
    one = "<ul><li><p>{}</p></li></ul>"
    out = md(one.format("a") + one.format("b") + one.format("c"))
    assert out == "- a\n\n* b\n\n- c\n"
    assert commonmark(out).count("<ul>") == 3


def test_adjacent_ordered_lists_switch_delimiter() -> None:
    assert md("<ol><li><p>a</p></li></ol><ol><li><p>b</p></li></ol>") == "1. a\n\n1) b\n"


def test_custom_raw_block_starts_an_html_block() -> None:
    out = md('<external-embed-component src="u"></external-embed-component>')
    assert out == '<external-embed-component src="u">\n</external-embed-component>\n'
    assert commonmark(out).startswith("<external-embed-component")


def test_task_checked_by_input_only() -> None:
    html = (
        '<ul data-type="taskList"><li data-type="taskItem">'
        '<label><input type="checkbox" checked></label><div><p>t</p></div></li></ul>'
    )
    assert md(html) == "- [x] t\n"


def test_blockquote(sample: str) -> None:
    assert "> quoted" in sample


def test_code_language(sample: str) -> None:
    assert "```python\ndef f():\n    return 1\n```" in sample


def test_code_containing_fence() -> None:
    assert md("<pre><code>a\n```\nb</code></pre>") == "````\na\n```\nb\n````\n"


def test_hr(sample: str) -> None:
    assert "\n---\n" in sample


def test_simple_table(sample: str) -> None:
    assert "| Key | Value |\n| --- | --- |\n| a\\|b | **x** |" in sample


def test_complex_table_is_raw() -> None:
    out = md((FIXTURES / "editor_complex_table.html").read_text())
    assert out == "<table><tbody><tr><th><p>H</p></th></tr><tr><td><p>one</p><p>two</p></td></tr></tbody></table>\n"


def test_table_without_header_row_is_raw() -> None:
    assert md("<table><tr><td><p>a</p></td></tr></table>").startswith("<table>")


def test_callout(sample: str) -> None:
    assert "> [!callout|emoji-unicode=💡|background=gray|icon-name=]\n>\n> callout body" in sample


def test_callout_drops_attrs_the_editor_derives_from_the_emoji() -> None:
    # Shape Plane stores after an API update (seen live 2026-12-09).
    url = "https://cdn.jsdelivr.net/npm/emoji-datasource-apple/img/apple/64/1f4a1.png"
    html = (
        f'<div data-emoji-unicode="💡" data-emoji-url="{url}" data-logo-in-use="emoji" data-background="gray" '
        'data-block-type="callout-component"><p>x</p></div>'
    )
    assert md(html) == "> [!callout|emoji-unicode=💡|background=gray]\n>\n> x\n"


def test_callout_keeps_non_default_logo_and_url() -> None:
    html = (
        '<div data-emoji-unicode="💡" data-emoji-url="https://x.test/e.png" data-logo-in-use="icon" '
        'data-block-type="callout-component"><p>x</p></div>'
    )
    assert md(html).startswith("> [!callout|emoji-unicode=💡|emoji-url=https://x.test/e.png|logo-in-use=icon]")


def test_images(sample: str) -> None:
    assert f"![](plane-asset:{ASSET})" in sample
    assert "see ![ext](https://img.example.com/x.png) here" in sample


def test_image_refs() -> None:
    conv = html_to_markdown((FIXTURES / "editor_sample.html").read_text())
    expected = [ImageRef(ASSET), ImageRef("https://img.example.com/x.png")]
    assert conv.images == expected
    assert image_refs((FIXTURES / "editor_sample.html").read_text()) == expected
    assert expected[0].asset_id == ASSET and expected[1].asset_id is None


def test_unknown_block_passes_through_cleaned(sample: str) -> None:
    line = next(line for line in sample.splitlines() if line.startswith("<external-embed-component"))
    assert 'src="https://embed.example.com/file"' in line
    assert "data-embed-data=" in line
    assert "data-id" not in line and ' id="' not in line


def test_unknown_inline_passes_through(sample: str) -> None:
    assert (
        'hi <mention-component entity_identifier="u-1" entity_name="user_mention"></mention-component> there' in sample
    )


def test_unknown_div_with_attributes_is_raw() -> None:
    assert (
        md('<div data-block-type="other" data-id="x"><p>a</p></div>') == '<div data-block-type="other"><p>a</p></div>\n'
    )


def test_plain_div_unwraps() -> None:
    assert md('<div data-id="x"><p>a</p></div>') == "a\n"


@pytest.mark.parametrize(
    "text",
    [
        "2 * 3 * 4",
        "a_b_c",
        "<b>not html</b>",
        "[not](a link)",
        "# not a heading",
        "- not a list",
        "1. not a list",
        "> not a quote",
        "~~not struck~~",
        "back\\slash",
        "&amp; entity",
    ],
)
def test_escaped_text_renders_back_to_itself(text: str) -> None:
    from html import escape

    out = md(f"<p>{escape(text)}</p>")
    rendered = MarkdownIt("commonmark").enable("strikethrough").render(out)
    assert rendered == f"<p>{escape(text, quote=False)}</p>\n"


def test_empty_input() -> None:
    assert md("") == "" and md(None) == ""


def test_callout_header_round_trip_with_awkward_values() -> None:
    from plane_wiki_mcp.convert.plane_html import decode_callout_header, encode_callout_header

    attrs = {"data-block-type": "callout-component", "data-icon-name": "a|b]c%d", "data-background": "gray", "x": "y"}
    header = encode_callout_header(attrs)
    assert header == "[!callout|icon-name=a%7Cb%5Dc%25d|background=gray]"
    assert decode_callout_header(header) == {
        "data-block-type": "callout-component",
        "data-icon-name": "a|b]c%d",
        "data-background": "gray",
    }
    assert decode_callout_header("[!note]") is None


def commonmark(markdown: str) -> str:
    return MarkdownIt("commonmark").enable(["strikethrough", "table"]).render(markdown)


@pytest.mark.parametrize("line", ["# b", "- b", "1. b", "---", "===", "> b"])
def test_lines_after_hard_break_stay_text(line: str) -> None:
    out = md(f"<p>a<br>{line}</p>")
    assert commonmark(out) == f"<p>a<br />\n{line.replace('>', '&gt;')}</p>\n"


def test_rule_like_paragraph_stays_text() -> None:
    assert commonmark(md("<p>---</p>")) == "<p>---</p>\n"


def test_bang_before_link_stays_a_link() -> None:
    assert commonmark(md('<p>Wow!<a href="https://u.test/">here</a></p>')) == (
        '<p>Wow!<a href="https://u.test/">here</a></p>\n'
    )


@pytest.mark.parametrize("bad", ['background="#ff0000"', 'style="background-color: #ff0000;"'])
def test_table_with_cell_formatting_is_raw(bad: str) -> None:
    html = f"<table><tr><th {bad}><p>H</p></th></tr><tr><td><p>c</p></td></tr></table>"
    assert md(html).startswith("<table>")


def test_table_editor_defaults_still_simple() -> None:
    # Shape Plane stores after an API update (seen live 2026-12-09).
    cell = 'colspan="1" rowspan="1" colwidth="150"'
    html = (
        f'<table><tbody><tr style=""><th {cell} background="none" style="background-color: none;">'
        '<p class="editor-paragraph-block" data-spacing-group="body">H</p></th></tr>'
        f'<tr style=""><td {cell} style=""><p class="editor-paragraph-block">c</p></td></tr></tbody></table>'
    )
    assert md(html) == "| H |\n| --- |\n| c |\n"


@pytest.mark.parametrize("bad", ['colspan="2"', 'colspan="2px"'])
def test_table_with_spans_is_raw(bad: str) -> None:
    assert md(f"<table><tr><th {bad}><p>H</p></th></tr></table>").startswith("<table>")


def test_images_inside_raw_blocks_are_listed() -> None:
    cell = f'<p>a</p><image-component src="{ASSET}"></image-component>'
    html = f"<table><tr><th><p>H</p></th></tr><tr><td>{cell}</td></tr></table>"
    assert html_to_markdown(html).images == [ImageRef(ASSET)]


def test_image_url_with_spaces_and_parens() -> None:
    out = md('<p><img src="https://x.test/a b(1).png" alt="x"></p>')
    assert out == "![x](<https://x.test/a b(1).png>)\n"
    assert '<img src="https://x.test/a%20b(1).png" alt="x" />' in commonmark(out)


def test_link_href_with_angle_brackets() -> None:
    out = md('<p><a href="https://x.test/a<b>c">t</a></p>')
    assert '<a href="https://x.test/a%3Cb%3Ec">t</a>' in commonmark(out)


def test_bad_list_start_does_not_crash() -> None:
    assert md('<ol start="x"><li><p>a</p></li></ol>') == "1. a\n"


def test_callout_value_with_newline_round_trips() -> None:
    from plane_wiki_mcp.convert.plane_html import decode_callout_header

    out = md('<div data-block-type="callout-component" data-x="a\nb"><p>body</p></div>')
    header = out.splitlines()[0].removeprefix("> ")
    assert decode_callout_header(header) == {"data-block-type": "callout-component", "data-x": "a\nb"}


def test_callout_with_non_data_attribute_is_raw() -> None:
    out = md('<div data-block-type="callout-component" style="color:red"><p>b</p></div>')
    assert out.startswith("<div ")


def test_inline_content_directly_in_list_item_is_one_paragraph() -> None:
    assert md("<ul><li>loose <strong>bold</strong> text</li></ul>") == "- loose **bold** text\n"


def test_unknown_element_beside_text_stays_inline() -> None:
    assert md('<ul><li>hi <mention-component id="m"></mention-component> there</li></ul>') == (
        '- hi <mention-component id="m"></mention-component> there\n'
    )


def test_adjacent_image_components_stay_separate_blocks() -> None:
    a, b = ASSET, "9c2a7e44-1d55-4b0e-8a31-5e6d7f8a9b00"
    html = f'<image-component src="{a}"></image-component><image-component src="{b}"></image-component>'
    assert md(html) == f"![](plane-asset:{a})\n\n![](plane-asset:{b})\n"


def test_unknown_wrapper_of_blocks_stays_raw() -> None:
    out = md("loose <figure><p>a</p><pre><code>x*y</code></pre></figure>")
    assert out == "loose\n\n<figure><p>a</p><pre><code>x*y</code></pre></figure>\n"


def test_ordered_list_from_zero() -> None:
    assert md('<ol start="0"><li><p>a</p></li></ol>') == "0. a\n"


def test_spaced_dash_rule_after_break_stays_text() -> None:
    assert commonmark(md("<p>foo<br>-- -</p>")) == "<p>foo<br />\n-- -</p>\n"


def test_bang_without_link_is_not_escaped() -> None:
    assert md("<p>Wow!</p>") == "Wow!\n"


def test_callout_body_starting_with_rule() -> None:
    from plane_wiki_mcp.convert.plane_html import decode_callout_header

    out = md('<div data-block-type="callout-component"><hr><p>x</p></div>')
    assert out == "> [!callout]\n>\n> ---\n>\n> x\n"
    assert decode_callout_header(out.splitlines()[0].removeprefix("> ")) is not None


@pytest.mark.parametrize("html,expected", [("<h1>foo<br></h1>", "# foo\n"), ("<p>foo<br></p>", "foo\n"), ("<br>", "")])
def test_trailing_break_leaves_no_backslash(html: str, expected: str) -> None:
    assert md(html) == expected


def test_newline_in_inline_code() -> None:
    assert md("<p>a <code>x\n# y</code></p>") == "a `x # y`\n"


def test_backslash_in_link_href_survives() -> None:
    assert '<a href="http://x/a%5C_b">l</a>' in commonmark(md('<p><a href="http://x/a\\_b">l</a></p>'))
