"""Markdown -> Plane page-editor HTML: the reverse of ``html_to_md``.

markdown-it parses CommonMark (plus tables and strikethrough, raw HTML allowed). A core
rule then rewrites the token stream into the editor's shapes, and render rules emit the
editor's wrappers. Raw HTML blocks are their own tokens, so they pass through untouched.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from html import escape
from typing import Any

from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML
from markdown_it.rules_core import StateCore
from markdown_it.token import Token
from markdown_it.utils import EnvType, OptionsDict

from plane_wiki_mcp.convert.plane_html import TASK_ITEM_TYPE, TASK_LIST_TYPE, ImageRef, decode_callout_header

_TASK_MARKER = re.compile(r"^\[([ xX])\](?:[ \t]+|\n|$)")
_HTML_TAG = re.compile(r"^<(/?)([A-Za-z][\w-]*)[^>]*?(/?)>$")
_VOID = frozenset({"br", "img", "input", "hr", "wbr", "area", "col", "embed", "source", "track"})
_BREAKS = ("softbreak", "hardbreak")


def markdown_to_html(markdown: str) -> str:
    """Editor HTML for ``markdown``. Raises InvalidAssetRef for a malformed ``plane-asset:`` image."""
    return _MD.render(markdown or "")


# ---- token rewriting ----------------------------------------------------------


def _close_index(tokens: list[Token], open_idx: int) -> int:
    """Index of the token closing ``tokens[open_idx]``."""
    opener = tokens[open_idx]
    closer = opener.type.removesuffix("_open") + "_close"
    for i in range(open_idx + 1, len(tokens)):
        if tokens[i].type == closer and tokens[i].level == opener.level:
            return i
    raise ValueError(f"unclosed {opener.type}")


def _first_inline(tokens: list[Token], item_idx: int) -> Token | None:
    """The inline token of a list item's first paragraph, if the item starts with one."""
    if item_idx + 2 < len(tokens) and tokens[item_idx + 1].type == "paragraph_open":
        inline = tokens[item_idx + 2]
        if inline.type == "inline" and inline.children and inline.children[0].type == "text":
            return inline
    return None


def _task_lists(tokens: list[Token]) -> None:
    """A bullet list whose every item starts with ``[ ]``/``[x]`` becomes a task list."""
    for i, token in enumerate(tokens):
        if token.type != "bullet_list_open":
            continue
        end = _close_index(tokens, i)
        items = [
            j for j in range(i + 1, end) if tokens[j].type == "list_item_open" and tokens[j].level == token.level + 1
        ]
        inlines = [_first_inline(tokens, j) for j in items]
        # Match the source, not the parsed text: an escaped "\\[ \\]" is literal text, not a checkbox.
        matches = [_TASK_MARKER.match(il.content) if il else None for il in inlines]
        if not items or not all(matches):
            continue
        token.attrSet("data-type", TASK_LIST_TYPE)
        for j, inline, match in zip(items, inlines, matches, strict=True):
            assert inline and inline.children and match  # for the type checker; all(matches) above
            checked = match.group(1) in "xX"
            tokens[j].meta["task"] = checked
            tokens[_close_index(tokens, j)].meta["task"] = checked
            first = inline.children[0]
            first.content = first.content[match.end() :]
            inline.content = inline.content[match.end() :]


def _strip_header(inline: Token) -> bool:
    """Drop the first line of ``inline``; True when nothing is left."""
    children = inline.children or []
    cut = next((k for k, c in enumerate(children) if c.type in _BREAKS), len(children))
    inline.children = children[cut + 1 :]
    inline.content = inline.content.partition("\n")[2]
    return not inline.children


def _callouts(tokens: list[Token]) -> None:
    """A blockquote opening with a ``[!callout|...]`` line becomes a callout div."""
    i = 0
    while i < len(tokens):
        token = tokens[i]
        i += 1
        if token.type != "blockquote_open" or tokens[i].type != "paragraph_open":
            continue
        inline = tokens[i + 1]
        attrs = decode_callout_header(inline.content.partition("\n")[0])
        if attrs is None:
            continue
        close = tokens[_close_index(tokens, i - 1)]
        token.tag = close.tag = "div"
        token.attrs = dict(attrs)
        if _strip_header(inline):
            del tokens[i : i + 3]  # the now-empty header paragraph


def _top_level_images(children: list[Token]) -> set[int]:
    """Indexes of images not inside a link or emphasis (those can't leave their paragraph)."""
    depth, found = 0, set()
    for k, child in enumerate(children):
        depth += child.nesting + _html_depth(child)
        if child.type == "image" and depth == 0:
            found.add(k)
    return found


def _html_depth(token: Token) -> int:
    """+1 / -1 for a raw inline HTML open / close tag (``<u>``, ``<span ...>``), else 0."""
    match = _HTML_TAG.match(token.content.strip()) if token.type == "html_inline" else None
    if match is None or match.group(3) or match.group(2).lower() in _VOID:
        return 0
    return -1 if match.group(1) else 1


def _image_block(image: Token, level: int) -> Token:
    block = Token("html_block", "", 0, level=level, block=True)
    block.content = _image_html(image)
    return block


def _image_blocks(tokens: list[Token]) -> list[Token]:
    """Split paragraphs around images: ``image-component`` is a block node in Plane."""
    out: list[Token] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        inline = tokens[i + 1] if token.type == "paragraph_open" else None
        children = (inline.children or []) if inline is not None else []
        images = _top_level_images(children)
        if inline is None or not images:
            out.append(token)
            i += 1
            continue
        run: list[Token] = []
        for k, child in enumerate([*children, None]):
            if child is not None and k not in images:
                run.append(child)
                continue
            out.extend(_paragraph(run, token.level))
            run = []
            if child is not None:
                out.append(_image_block(child, token.level))
        i += 3  # paragraph_open, inline, paragraph_close
    return out


def _trim(children: list[Token]) -> list[Token]:
    """``children`` minus edge line breaks and edge whitespace."""
    while children and children[0].type in _BREAKS:
        children = children[1:]
    while children and children[-1].type in _BREAKS:
        children = children[:-1]
    if children and children[0].type == "text":
        children[0].content = children[0].content.lstrip()
    if children and children[-1].type == "text":
        children[-1].content = children[-1].content.rstrip()
    return children


def _paragraph(children: list[Token], level: int) -> list[Token]:
    """A paragraph of ``children`` minus edge line breaks and whitespace; nothing if that leaves it empty."""
    children = _trim(children)
    if not any(c.type != "text" or c.content for c in children):
        return []
    inline = Token("inline", "", 0, level=level + 1, children=children, block=True)
    return [
        Token("paragraph_open", "p", 1, level=level, block=True),
        inline,
        Token("paragraph_close", "p", -1, level=level, block=True),
    ]


def _image_html(token: Token) -> str:
    src = ImageRef.from_markdown_url(str(token.attrGet("src") or "")).src
    alt = RendererHTML().renderInlineAsText(token.children or [], _MD.options, {})
    alt_attr = f' alt="{escape(alt, quote=True)}"' if alt else ""
    return f'<image-component src="{escape(src, quote=True)}"{alt_attr}></image-component>'


def _plane_shapes(state: StateCore) -> None:
    tokens = state.tokens
    for token in tokens:
        if token.type in ("paragraph_open", "paragraph_close"):
            token.hidden = False  # the editor wants <p> even in tight list items
        if token.type in ("th_open", "td_open"):
            token.attrs.pop("style", None)  # Plane tables have no column alignment
    _task_lists(tokens)
    _callouts(tokens)
    state.tokens = _image_blocks(tokens)


# ---- rendering ----------------------------------------------------------------

_Rule = Any  # markdown-it render rule: (self, tokens, idx, options, env) -> str
_drop: _Rule = lambda *a: ""  # noqa: E731


def _wrap(before: str = "", after: str = "") -> _Rule:
    def rule(self: RendererHTML, tokens: Sequence[Token], idx: int, options: OptionsDict, env: EnvType) -> str:
        return before + self.renderToken(tokens, idx, options, env) + after

    return rule


def _list_item(self: RendererHTML, tokens: Sequence[Token], idx: int, options: OptionsDict, env: EnvType) -> str:
    token = tokens[idx]
    if "task" not in token.meta:
        return self.renderToken(tokens, idx, options, env)
    if token.nesting == -1:
        return "</div></li>\n"
    checked = token.meta["task"]
    box = '<input type="checkbox" checked="checked">' if checked else '<input type="checkbox">'
    state = "true" if checked else "false"
    return f'<li data-type="{TASK_ITEM_TYPE}" data-checked="{state}"><label>{box}<span></span></label><div>'


def _build() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])
    md.core.ruler.push("plane_shapes", _plane_shapes)
    for cell in ("th", "td"):
        md.add_render_rule(f"{cell}_open", _wrap(after="<p>"))
        md.add_render_rule(f"{cell}_close", _wrap(before="</p>"))
    # Plane tables are <table><tbody> with header cells in the first row, no <thead>.
    md.add_render_rule("table_open", lambda *a: "<table><tbody>\n")
    md.add_render_rule("table_close", lambda *a: "</tbody></table>\n")
    for name in ("thead_open", "thead_close", "tbody_open", "tbody_close"):
        md.add_render_rule(name, _drop)
    md.add_render_rule("list_item_open", _list_item)
    md.add_render_rule("list_item_close", _list_item)
    md.add_render_rule("image", lambda self, tokens, idx, *a: _image_html(tokens[idx]))  # left inline: cells, links
    md.add_render_rule("hardbreak", lambda *a: "<br>")  # no newline: it would read back as a space
    return md


_MD = _build()
