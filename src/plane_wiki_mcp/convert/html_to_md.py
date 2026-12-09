"""Plane editor HTML -> markdown.

Elements with a markdown form are converted; everything else passes through as
raw HTML (minus editor bookkeeping attributes), so a page read here and
written back keeps content markdown can't express.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from html import escape as html_escape

from bs4 import Comment, NavigableString, Tag
from bs4.element import PageElement
from markdown_it.common.html_blocks import block_names

from plane_wiki_mcp.convert.plane_html import (
    CALLOUT_BLOCK_TYPE,
    EMOJI_TYPE,
    IMAGE_TAGS,
    TABLE_DEFAULT_ATTRS,
    TABLE_LAYOUT_ATTRS,
    TASK_LIST_TYPE,
    ImageRef,
    content_attrs,
    encode_callout_header,
    parse,
)

INLINE_MARKS = {"strong": "**", "b": "**", "em": "*", "i": "*", "s": "~~", "del": "~~", "strike": "~~"}
HEADINGS = {f"h{n}": n for n in range(1, 7)}

_ESCAPE_CHARS = re.compile(r"([\\`*_\[\]<>~])")
_ENTITY = re.compile(r"&(?=#?\w+;)")
_LEADING_BLOCK = re.compile(r"^(#{1,6}(?=\s|$)|>|[-+*](?=\s|$)|[-=]+\s*$|-(?:\s*-){2,}\s*$)")
_TRAILING_BREAKS = re.compile(r"(?:\\\n|\s)+$")
_LEADING_ORDERED = re.compile(r"^(\d+)([.)])(?=\s|$)")


@dataclass
class Conversion:
    markdown: str
    images: list[ImageRef] = field(default_factory=list)


def html_to_markdown(html: str | None) -> Conversion:
    renderer = _Renderer()
    body = renderer.blocks(parse(html).children).strip()
    return Conversion(markdown=f"{body}\n" if body else "", images=list(renderer.images))


HARD_BREAK = "\\\n"
HTML_BLOCK_NAMES = frozenset(block_names)


def _escape(text: str) -> str:
    text = _ESCAPE_CHARS.sub(r"\\\1", text.replace("\n", " "))
    return _ENTITY.sub(r"\\&", text)


_UNESCAPED_PIPE = re.compile(r"(?<!\\)((?:\\\\)*)\|")


def _escape_pipes(cell: str) -> str:
    """Escape every ``|`` in a rendered table cell: GFM splits cells on it even inside code,
    link destinations and raw HTML attributes, and un-escapes ``\\|`` before parsing the cell."""
    return _UNESCAPED_PIPE.sub(r"\1\\|", cell)


def _tidy(text: str) -> str:
    """Strip surrounding whitespace and trailing hard breaks (a break at the end shows as a stray backslash)."""
    return _TRAILING_BREAKS.sub("", text).strip()


def _escape_leading(text: str) -> str:
    """Stop a line's first characters being read as a heading, quote, list marker or rule."""
    body = text.lstrip(" ")
    pad = text[: len(text) - len(body)]
    if _LEADING_BLOCK.match(body):
        return pad + "\\" + body
    return pad + _LEADING_ORDERED.sub(r"\1\\\2", body, count=1)


def _escape_lines(text: str) -> str:
    """``_escape_leading`` for every line of a paragraph, including those after hard breaks."""
    return HARD_BREAK.join(_escape_leading(line) for line in text.split(HARD_BREAK))


def _destination(url: str) -> str:
    """A link or image destination, in angle brackets when it holds spaces, parentheses or brackets."""
    url = url.replace("\\", "\\\\")
    if not re.search(r"[\s()<>]", url):
        return url
    return "<" + url.replace("<", "\\<").replace(">", "\\>") + ">"


def _int_attr(tag: Tag, name: str) -> int | None:
    """An integer attribute, 1 when absent, None when unparseable."""
    value = tag.get(name)
    if value is None or value == "":
        return 1
    try:
        return int(str(value))
    except ValueError:
        return None


def _fence(text: str, min_len: int = 1) -> str:
    """A backtick run at least ``min_len`` long that doesn't occur inside ``text``."""
    fence = "`" * min_len
    while fence in text:
        fence += "`"
    return fence


def _clean(tag: Tag) -> Tag:
    """A copy of ``tag`` with editor bookkeeping attributes removed throughout."""
    tag = copy.copy(tag)
    for el in [tag, *tag.find_all(True)]:
        kept = content_attrs(el)
        el.attrs.clear()
        el.attrs.update(kept)
    return tag


def _no_blank_lines(html: str) -> str:
    """Raw HTML with no blank line, which would end a CommonMark HTML block early.

    The second newline of each pair becomes ``&#10;``, the same character to an HTML parser.
    """
    return re.sub(r"\n[ \t]*\n", lambda m: m.group(0)[:-1] + "&#10;", html)


RAW_TEXT_TAGS = ("script", "style", "textarea")  # an HTML parser doesn't decode entities in these


def _open_tag(name: str, attrs: dict[str, str]) -> str:
    # A newline inside the open tag would stop it starting an HTML block.
    rendered = "".join(f' {k}="{html_escape(v, quote=True).replace(chr(10), "&#10;")}"' for k, v in attrs.items())
    return f"<{name}{rendered}>"


def _indent(text: str, width: int) -> str:
    pad = " " * width
    return "\n".join(pad + line if line else line for line in text.split("\n"))


def _quote(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.split("\n"))


@dataclass
class _ListState:
    """The last block ``segments`` emitted, if a list, and whether it used the alternative marker."""

    prev: str | None = None
    alt: bool = False


class _Renderer:
    def __init__(self) -> None:
        self.images: dict[ImageRef, None] = {}  # ordered set
        self.block_handlers: dict[str, Callable[[Tag], str]] = {
            **{h: self.heading for h in HEADINGS},
            "p": lambda t: _escape_lines(_tidy(self.inline(t.children))),
            "ul": lambda t: self.list_block(t, ordered=False),
            "ol": lambda t: self.list_block(t, ordered=True),
            "blockquote": self.blockquote,
            "pre": self.code_block,
            "hr": lambda t: "---",
            "table": self.table,
            "div": self.div,
            **{name: self.image for name in IMAGE_TAGS},
        }
        self.inline_handlers: dict[str, Callable[[Tag, bool], str]] = {
            **{m: self.marked for m in INLINE_MARKS},
            "code": lambda t, tbl: self.inline_code(t.get_text()),
            "a": self.link,
            "br": lambda t, tbl: "<br>" if tbl else "\\\n",
            "span": self.span,
            "u": lambda t, tbl: f"<u>{self.inline(t.children, tbl)}</u>",
            "label": lambda t, tbl: "",
            "input": lambda t, tbl: "",
            "p": lambda t, tbl: self.inline(t.children, tbl),
            "div": lambda t, tbl: self.inline(t.children, tbl),
            **{name: (lambda t, tbl: self.image(t)) for name in IMAGE_TAGS},
        }

    # ---- blocks -------------------------------------------------------------

    def _kind(self, node: PageElement) -> str | None:
        if isinstance(node, Comment):
            return None
        if isinstance(node, NavigableString):
            return "inline" if str(node).strip() else "space"
        if not isinstance(node, Tag):
            return None
        if node.name in self.block_handlers and node.name != "img":
            return "block"  # image-component is a block node in Plane; <img> is inline
        if node.name in self.inline_handlers:
            return "inline"
        if any(d.name in self.block_handlers for d in node.find_all(True)):
            return "block"  # an unknown wrapper around block content stays raw HTML
        return "unknown"

    def segments(self, nodes: Iterable[PageElement], state: _ListState | None = None) -> list[tuple[str, bool]]:
        """Render a container's children as blocks: ``(markdown, is_list)`` pairs.

        Two lists of one kind in a row would merge into one list in markdown, so each list
        directly after one of its kind switches marker ("-"/"*", "."/")").

        Consecutive inline content (text, marks, links, images) forms one paragraph. An unknown
        element joins a neighbouring inline run, and otherwise stands as a raw HTML block.
        """
        items = [(n, k) for n in nodes if (k := self._kind(n)) is not None]
        solid = [k for _, k in items if k != "space"]
        kinds, j = [], 0
        for _, kind in items:
            if kind == "unknown":
                near = solid[max(j - 1, 0) : j + 2]
                kind = "inline" if "inline" in near else "block"
            if kind != "space":
                j += 1
            kinds.append(kind)

        out: list[tuple[str, bool]] = []
        run: list[PageElement] = []
        state = state or _ListState()

        def flush() -> None:
            text = _escape_lines(_tidy(self.inline(run)))
            if text:
                out.append((text, False))
                state.prev = None
            run.clear()

        for (node, _), kind in zip(items, kinds, strict=True):
            if kind in ("inline", "space"):
                run.append(node)
                continue
            flush()
            assert isinstance(node, Tag)
            if node.name == "div" and not content_attrs(node):
                out.extend(self.segments(node.children, state))  # a plain wrapper adds nothing
                continue
            is_list = node.name in ("ul", "ol")
            alt = is_list and node.name == state.prev and not state.alt
            rendered = self.list_block(node, node.name == "ol", alt) if is_list else self.block(node)
            if rendered:
                out.append((rendered, is_list))
                state.prev, state.alt = (node.name, alt) if is_list else (None, False)
        flush()
        return out

    def blocks(self, nodes: Iterable[PageElement]) -> str:
        return "\n\n".join(text for text, _ in self.segments(nodes))

    def block(self, tag: Tag) -> str:
        handler = self.block_handlers.get(tag.name)
        if handler is not None:
            return handler(tag)
        if tag.name in self.inline_handlers:
            return _escape_lines(_tidy(self.inline([tag])))
        return self.raw(tag)

    def raw(self, tag: Tag) -> str:
        """``tag`` as cleaned raw HTML, recording any images inside it."""
        cleaned = _clean(tag)
        for img in [cleaned] if cleaned.name in IMAGE_TAGS else cleaned.find_all(IMAGE_TAGS):
            src = str(img.get("src") or "").strip()
            if src:
                self.images[ImageRef(src)] = None
        # Entities aren't decoded inside raw-text elements or comments, so leave those alone.
        literal = cleaned.name in RAW_TEXT_TAGS or cleaned.find(RAW_TEXT_TAGS) is not None
        literal = literal or cleaned.find(string=lambda t: isinstance(t, Comment)) is not None
        guard = (lambda html: html) if literal else _no_blank_lines
        if cleaned.name in HTML_BLOCK_NAMES or cleaned.is_empty_element:
            return guard(str(cleaned))
        # CommonMark only starts an HTML block at a custom tag if the tag ends its line.
        inner = cleaned.decode_contents().strip("\n")
        open_tag = _open_tag(cleaned.name, {k: str(v) for k, v in cleaned.attrs.items()})
        return guard(f"{open_tag}\n{inner}</{cleaned.name}>")

    def heading(self, tag: Tag) -> str:
        text = self.inline(tag.children).replace(HARD_BREAK, " ").strip()
        return f"{'#' * HEADINGS[tag.name]} {text}" if text else ""

    def blockquote(self, tag: Tag) -> str:
        inner = self.blocks(tag.children)
        return _quote(inner) if inner else ""

    def div(self, tag: Tag) -> str:
        attrs = content_attrs(tag)
        # A callout whose attributes all fit the header converts; any other attribute keeps it raw.
        if tag.get("data-block-type") == CALLOUT_BLOCK_TYPE and all(k.startswith("data-") for k in attrs):
            body = self.blocks(tag.children)
            header = encode_callout_header(attrs)
            # A blank quoted line keeps the header out of the body's first paragraph.
            return _quote(f"{header}\n\n{body}" if body else header)
        return self.raw(tag)  # plain divs never get here: segments() flattens them

    def list_block(self, tag: Tag, ordered: bool, alt: bool = False) -> str:
        if not ordered and tag.get("data-type") == TASK_LIST_TYPE:
            return self.task_list(tag, alt)
        parsed = _int_attr(tag, "start") if ordered else 1
        start = 1 if parsed is None else parsed
        bullet, delim = ("* ", ") ") if alt else ("- ", ". ")
        items = []
        for i, li in enumerate(tag.find_all("li", recursive=False)):
            marker = f"{start + i}{delim}" if ordered else bullet
            items.append(self.list_item(marker, li.children))
        return "\n".join(items)

    def task_list(self, tag: Tag, alt: bool) -> str:
        bullet = "* " if alt else "- "
        items = []
        for li in tag.find_all("li", recursive=False):
            box = li.find("input")
            checked = li.get("data-checked") == "true" or (box is not None and box.has_attr("checked"))
            body = li.find("div", recursive=False)
            children = (
                body.children if body is not None else [c for c in li.children if getattr(c, "name", None) != "label"]
            )
            items.append(self.list_item(bullet + ("[x] " if checked else "[ ] "), children, indent=2))
        return "\n".join(items)

    def list_item(self, marker: str, children: Iterable[PageElement], indent: int | None = None) -> str:
        parts: list[str] = []
        for rendered, is_list in self.segments(children):
            # A nested list hugs the text above it; separate paragraphs need a blank line.
            if parts:
                parts.append("\n" if is_list else "\n\n")
            parts.append(rendered)
        first, _, rest = "".join(parts).partition("\n")
        width = len(marker) if indent is None else indent
        return marker + first + ("\n" + _indent(rest, width) if rest else "")

    def code_block(self, tag: Tag) -> str:
        code = tag.find("code")
        text = (code or tag).get_text()
        lang = ""
        if code is not None:
            for cls in str(code.get("class") or "").split():
                if cls.startswith("language-"):
                    lang = cls.removeprefix("language-")
        fence = _fence(text, min_len=3)
        return f"{fence}{lang}\n{text.rstrip(chr(10))}\n{fence}"

    def table(self, tag: Tag) -> str:
        rows = tag.find_all("tr")
        if not rows or not self._simple_table(tag, rows):
            return self.raw(tag)
        lines = []
        for i, row in enumerate(rows):
            cells = [self.cell(c) for c in row.find_all(["th", "td"], recursive=False)]
            lines.append("| " + " | ".join(cells) + " |")
            if i == 0:
                lines.append("|" + "|".join(" --- " for _ in cells) + "|")
        return "\n".join(lines)

    @staticmethod
    def _simple_table(table: Tag, rows: list[Tag]) -> bool:
        """Header row first, one paragraph per cell, and no attribute a pipe table would lose."""
        if not all(c.name == "th" for c in rows[0].find_all(["th", "td"], recursive=False)):
            return False
        for el in [table, *table.find_all(["tbody", "thead", "tr", "th", "td"])]:
            for key, value in content_attrs(el).items():
                if key not in TABLE_LAYOUT_ATTRS and value.strip() not in TABLE_DEFAULT_ATTRS.get(key, ()):
                    return False
        for row in rows:
            for cell in row.find_all(["th", "td"], recursive=False):
                blocks = [c for c in cell.children if isinstance(c, Tag)]
                if len(blocks) > 1 or (blocks and blocks[0].name != "p"):
                    return False
        return True

    def cell(self, cell: Tag) -> str:
        p = cell.find("p", recursive=False)
        return _escape_pipes(self.inline((p or cell).children, in_table=True).strip())

    # ---- inline -------------------------------------------------------------

    def inline(self, nodes: Iterable[PageElement], in_table: bool = False) -> str:
        out = ""
        for node in nodes:
            part = self.inline_node(node, in_table)
            # "!" right before a link would turn it into an image.
            if part.startswith("[") and out.endswith("!") and not out.endswith("\\!"):
                out = out[:-1] + "\\!"
            out += part
        return out

    def inline_node(self, node: PageElement, in_table: bool) -> str:
        if isinstance(node, Comment):
            return ""
        if isinstance(node, NavigableString):
            return _escape(str(node))
        if not isinstance(node, Tag):
            return ""
        handler = self.inline_handlers.get(node.name)
        if handler is not None:
            return handler(node, in_table)
        # Unknown inline element: keep it as raw HTML around its converted content.
        return f"{_open_tag(node.name, content_attrs(node))}{self.inline(node.children, in_table)}</{node.name}>"

    def marked(self, tag: Tag, in_table: bool) -> str:
        return self.mark(INLINE_MARKS[tag.name], self.inline(tag.children, in_table))

    @staticmethod
    def mark(marker: str, content: str) -> str:
        stripped = content.strip()
        if not stripped:
            return content
        lead = content[: len(content) - len(content.lstrip())]
        trail = content[len(content.rstrip()) :]
        return f"{lead}{marker}{stripped}{marker}{trail}"

    @staticmethod
    def inline_code(text: str) -> str:
        text = text.replace("\n", " ")  # code spans can't hold line breaks
        ticks = _fence(text)
        pad = " " if text.startswith("`") or text.endswith("`") else ""
        return f"{ticks}{pad}{text}{pad}{ticks}"

    def link(self, tag: Tag, in_table: bool) -> str:
        href = str(tag.get("href") or "")
        text = self.inline(tag.children, in_table).strip() or _escape(href)
        return f"[{text}]({_destination(href)})"

    def span(self, tag: Tag, in_table: bool) -> str:
        if tag.get("data-type") == EMOJI_TYPE:
            return tag.get_text()
        attrs = content_attrs(tag)
        content = self.inline(tag.children, in_table)
        return f"{_open_tag('span', attrs)}{content}</span>" if attrs else content

    def image(self, tag: Tag) -> str:
        src = str(tag.get("src") or "").strip()
        if not src:
            return ""
        ref = ImageRef(src)
        self.images[ref] = None
        return f"![{_escape(str(tag.get('alt') or ''))}]({_destination(ref.markdown_url)})"
