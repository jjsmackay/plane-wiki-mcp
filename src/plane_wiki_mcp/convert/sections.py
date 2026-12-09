"""Section-level splicing over Plane page HTML.

A section is a top-level heading and every node after it up to the next top-level heading of
the same or a higher level. Untouched nodes are written back as stored; only the new content
goes through the markdown converter.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from bs4 import NavigableString, Tag
from bs4.element import PageElement

from plane_wiki_mcp.convert.plane_html import HEADINGS, parse

Action = Literal["replace", "append", "prepend", "insert_before", "insert_after", "delete"]
Placement = Literal["append", "prepend", "insert_before", "insert_after"]  # actions that only add content
_PAGE_ACTIONS = frozenset({"append", "prepend"})


class SectionError(ValueError):
    """The request can't be applied; nothing should be written."""


@dataclass(frozen=True)
class _Heading:
    index: int  # position among the top-level nodes
    level: int
    text: str


def check_args(action: Action, section: str | None, has_content: bool) -> None:
    """Refuse an action/section/content combination that can't apply to any page."""
    if action == "delete" and has_content:
        raise SectionError("delete takes no markdown: it removes the section.")
    if action != "delete" and not has_content:
        raise SectionError(f"{action} needs markdown.")
    if section is None and action not in _PAGE_ACTIONS:
        raise SectionError(f"{action} needs a section: only append and prepend apply to the whole page.")


def _norm(text: str) -> str:
    return " ".join(text.split())


def _blocks(html: str | None) -> list[PageElement]:
    """Top-level nodes, without the whitespace between blocks (it carries no content)."""
    return [n for n in parse(html).children if str(n).strip()]


def _headings(nodes: list[PageElement]) -> list[_Heading]:
    return [
        _Heading(i, HEADINGS[node.name], _norm(node.get_text()))
        for i, node in enumerate(nodes)
        if isinstance(node, Tag) and node.name in HEADINGS
    ]


def _find(found: list[_Heading], section: str, occurrence: int | None) -> _Heading:
    wanted = _norm(section)
    matches = [h for h in found if h.text == wanted] or [h for h in found if h.text.casefold() == wanted.casefold()]
    if not matches:
        listed = ", ".join(repr(h.text) for h in found) or "none"
        raise SectionError(f"No heading matches {section!r}. Headings on this page: {listed}.")
    if occurrence is None:
        if len(matches) > 1:
            raise SectionError(f"{len(matches)} headings match {section!r}; pass occurrence (1-{len(matches)}).")
        return matches[0]
    if not 1 <= occurrence <= len(matches):
        raise SectionError(f"occurrence {occurrence} is out of range: {len(matches)} heading(s) match {section!r}.")
    return matches[occurrence - 1]


def splice(
    html: str | None,
    action: Action,
    new_html: str = "",
    section: str | None = None,
    occurrence: int | None = None,
) -> str:
    """Return the page HTML with new_html placed per action, relative to section (or the whole page)."""
    new_nodes = _blocks(new_html)
    check_args(action, section, bool(new_nodes))
    nodes = _blocks(html)
    if section is None:
        at = len(nodes) if action == "append" else 0
        return _join(nodes[:at] + new_nodes + nodes[at:])
    found = _headings(nodes)
    start = _find(found, section, occurrence)
    end = next((h.index for h in found if h.index > start.index and h.level <= start.level), len(nodes))
    head, body = start.index, start.index + 1
    cuts: dict[str, tuple[int, int]] = {
        "replace": (body, end),
        "append": (end, end),
        "prepend": (body, body),
        "insert_before": (head, head),
        "insert_after": (end, end),  # same point as append: the section's end, named for intent
        "delete": (head, end),
    }
    lo, hi = cuts[action]
    return _join(nodes[:lo] + new_nodes + nodes[hi:])


def _join(nodes: list[PageElement]) -> str:
    # str() on a bare text node gives the decoded text; output_ready() keeps it escaped (and comments delimited).
    return "".join(n.output_ready() if isinstance(n, NavigableString) else str(n) for n in nodes)
