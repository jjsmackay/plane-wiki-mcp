from __future__ import annotations

import pytest

from plane_wiki_mcp.convert.sections import SectionError, splice

PAGE = (
    "<p>intro</p>"
    "<h1>Top</h1><p>t</p>"
    "<h2>A</h2><p>a1</p><h3>A.1</h3><p>a2</p>"
    "<h2>B</h2><p>b</p>"
    '<div data-block-type="callout-component"><h2>Hidden</h2></div>'
)
NEW = "<p>new</p>"


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        ("replace", "<h2>A</h2><p>new</p><h2>B</h2>"),
        ("append", "<h2>A</h2><p>a1</p><h3>A.1</h3><p>a2</p><p>new</p><h2>B</h2>"),
        ("prepend", "<h2>A</h2><p>new</p><p>a1</p>"),
        ("insert_before", "<p>t</p><p>new</p><h2>A</h2>"),
        ("insert_after", "<p>a2</p><p>new</p><h2>B</h2>"),
    ],
)
def test_actions(action: str, expected: str) -> None:
    out = splice(PAGE, action, NEW, section="A")  # type: ignore[arg-type]
    assert expected in out
    assert out.startswith("<p>intro</p><h1>Top</h1><p>t</p>")
    assert out.endswith("<h2>B</h2><p>b</p>" + PAGE.split("<p>b</p>")[1])


def test_delete_takes_subsections() -> None:
    assert splice(PAGE, "delete", section="A") == PAGE.replace("<h2>A</h2><p>a1</p><h3>A.1</h3><p>a2</p>", "")


def test_section_runs_to_next_same_or_higher_heading() -> None:
    out = splice(PAGE, "replace", NEW, section="Top")
    assert out == "<p>intro</p><h1>Top</h1><p>new</p>"  # no h1 follows, so it runs to the end


def test_last_section_runs_to_end() -> None:
    assert splice("<h2>A</h2><p>a</p>", "append", NEW, section="A") == "<h2>A</h2><p>a</p><p>new</p>"


@pytest.mark.parametrize(("action", "expected"), [("append", PAGE + NEW), ("prepend", NEW + PAGE)])
def test_whole_page(action: str, expected: str) -> None:
    assert splice(PAGE, action, NEW) == expected  # type: ignore[arg-type]


def test_whole_page_on_empty_body() -> None:
    assert splice(None, "append", NEW) == NEW


@pytest.mark.parametrize(("action", "new"), [("replace", NEW), ("insert_after", NEW), ("delete", "")])
def test_whole_page_refuses_other_actions(action: str, new: str) -> None:
    with pytest.raises(SectionError, match="needs a section"):
        splice(PAGE, action, new)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("action", "new", "error"), [("delete", NEW, "takes no"), ("replace", "\n ", "needs markdown")]
)
def test_content_rules(action: str, new: str, error: str) -> None:
    with pytest.raises(SectionError, match=error):
        splice(PAGE, action, new, section="A")  # type: ignore[arg-type]


def test_whitespace_between_blocks_is_dropped() -> None:
    assert (
        splice("<h2>A</h2>\n<p>a</p>\n", "replace", "<p>x</p>\n<p>y</p>\n", section="A") == "<h2>A</h2><p>x</p><p>y</p>"
    )


def test_no_match_lists_headings() -> None:
    with pytest.raises(SectionError, match="'Top', 'A', 'A.1', 'B'"):
        splice(PAGE, "replace", NEW, section="Nope")


def test_headings_in_containers_are_not_sections() -> None:
    with pytest.raises(SectionError, match="No heading"):
        splice(PAGE, "replace", NEW, section="Hidden")


def test_match_normalises_whitespace_and_markup() -> None:
    html = "<h2>Next   <strong>steps</strong></h2><p>x</p>"
    assert splice(html, "replace", NEW, section=" Next steps ") == "<h2>Next   <strong>steps</strong></h2><p>new</p>"


def test_exact_match_wins_over_case_insensitive() -> None:
    html = "<h2>notes</h2><p>1</p><h2>Notes</h2><p>2</p>"
    assert splice(html, "replace", NEW, section="Notes") == "<h2>notes</h2><p>1</p><h2>Notes</h2><p>new</p>"
    assert splice("<h2>Notes</h2><p>1</p>", "delete", section="NOTES") == ""


def test_ambiguous_needs_occurrence() -> None:
    html = "<h2>Notes</h2><p>1</p><h2>Notes</h2><p>2</p>"
    with pytest.raises(SectionError, match="2 headings match"):
        splice(html, "replace", NEW, section="Notes")
    assert (
        splice(html, "replace", NEW, section="Notes", occurrence=2) == "<h2>Notes</h2><p>1</p><h2>Notes</h2><p>new</p>"
    )
    with pytest.raises(SectionError, match="out of range"):
        splice(html, "replace", NEW, section="Notes", occurrence=3)


def test_untouched_nodes_keep_attributes() -> None:
    html = (
        '<h2>A</h2><p class="editor-paragraph-block" data-id="x">a</p>'
        '<h2>B</h2><table><tr><td colwidth="150">c</td></tr></table>'
    )
    out = splice(html, "replace", NEW, section="B")
    assert out.startswith('<h2>A</h2><p class="editor-paragraph-block" data-id="x">a</p>')


def test_untouched_loose_text_and_comments_survive() -> None:
    html = "x &lt;script&gt; y<!-- keep --><h2>A</h2><p>a</p>"
    assert splice(html, "replace", NEW, section="A") == "x &lt;script&gt; y<!-- keep --><h2>A</h2><p>new</p>"
