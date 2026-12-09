"""Plane's page-editor HTML vocabulary, shared by both conversion directions."""

from __future__ import annotations

import re
from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)

ASSET_SCHEME = "plane-asset:"
IMAGE_TAGS = ("image-component", "img")
EMOJI_TYPE = "emoji"
TASK_LIST_TYPE = "taskList"
TASK_ITEM_TYPE = "taskItem"
CALLOUT_BLOCK_TYPE = "callout-component"
CALLOUT_MARKER = "callout"

# Attributes the editor adds for its own bookkeeping; never content.
DROP_ATTRS = frozenset({"data-id", "class", "data-spacing-group"})
# Values the editor writes for an unformatted table cell (it re-renders tables this way on every update).
TABLE_DEFAULT_ATTRS = {
    "colspan": frozenset({"1"}),
    "rowspan": frozenset({"1"}),
    "background": frozenset({"none"}),
    "style": frozenset({"", "background-color: none;"}),
}
TABLE_LAYOUT_ATTRS = frozenset({"colwidth"})  # the editor fills these in; markdown can't carry them
HEADINGS = {f"h{n}": n for n in range(1, 7)}


def parse(html: str | None) -> BeautifulSoup:
    """Parse editor HTML with every attribute as a plain string (no list-valued class)."""
    return BeautifulSoup(html or "", "html.parser", multi_valued_attributes=None)


def content_attrs(tag: Tag) -> dict[str, str]:
    """``tag``'s attributes minus editor bookkeeping (``id`` too when it only repeats ``data-id``)."""
    data_id = tag.get("data-id")
    return {k: str(v) for k, v in tag.attrs.items() if k not in DROP_ATTRS and not (k == "id" and v == data_id)}


class InvalidAssetRef(ValueError):
    """A ``plane-asset:`` URL whose id isn't an asset UUID."""


@dataclass(frozen=True)
class ImageRef:
    """An image a page embeds: an uploaded asset (its src is a UUID) or an external URL."""

    src: str

    def __post_init__(self) -> None:
        if UUID_RE.match(self.src):  # one spelling per asset, whichever direction it came from
            object.__setattr__(self, "src", self.src.lower())

    @property
    def asset_id(self) -> str | None:
        return self.src if UUID_RE.match(self.src) else None

    @property
    def markdown_url(self) -> str:
        return f"{ASSET_SCHEME}{self.src}" if self.asset_id else self.src

    @classmethod
    def from_markdown_url(cls, url: str) -> ImageRef:
        """The reverse of ``markdown_url``; raises InvalidAssetRef for a malformed ``plane-asset:`` id."""
        if not url.startswith(ASSET_SCHEME):
            return cls(url)
        asset = url.removeprefix(ASSET_SCHEME)
        if not UUID_RE.match(asset):
            raise InvalidAssetRef(f"{url!r} is not a plane-asset:<asset-id> reference")
        return cls(asset)

    def as_dict(self) -> dict[str, str]:
        return {"asset_id": self.src} if self.asset_id else {"url": self.src}


def image_refs(html: str | None) -> list[ImageRef]:
    """Images embedded in ``html``, in document order, without duplicates."""
    refs: dict[ImageRef, None] = {}
    for tag in parse(html).find_all(IMAGE_TAGS):
        src = str(tag.get("src") or "").strip()
        if src:
            refs[ImageRef(src)] = None
    return list(refs)


# ---- callout header: [!callout|key=value|...] --------------------------------
# Values are percent-escaped for the characters that would break the header or its line.

_CALLOUT_ESCAPES = (("%", "%25"), ("|", "%7C"), ("]", "%5D"), ("\n", "%0A"), ("\r", "%0D"))
CALLOUT_SKIP = frozenset({"data-block-type"})
_EMOJI_CDN = "https://cdn.jsdelivr.net/npm/emoji-datasource-apple/img/apple/64/"


def _editor_derived(attrs: dict[str, str]) -> dict[str, str]:
    """Callout attributes the editor fills in from the emoji, so markdown can leave them out."""
    emoji = attrs.get("data-emoji-unicode")
    if not emoji:
        return {}
    url = _EMOJI_CDN + "-".join(f"{ord(ch):x}" for ch in emoji) + ".png"
    return {"data-logo-in-use": "emoji", "data-emoji-url": url}


def encode_callout_header(attrs: dict[str, str]) -> str:
    """``[!callout|k=v|...]`` from a callout's content attributes (``data-`` prefix dropped)."""
    parts = [CALLOUT_MARKER]
    derived = _editor_derived(attrs)
    for key, value in attrs.items():
        if not key.startswith("data-") or key in CALLOUT_SKIP or derived.get(key) == value:
            continue
        for raw, escaped in _CALLOUT_ESCAPES:
            value = value.replace(raw, escaped)
        parts.append(f"{key.removeprefix('data-')}={value}")
    return "[!" + "|".join(parts) + "]"


def decode_callout_header(header: str) -> dict[str, str] | None:
    """The ``data-*`` attributes a callout header encodes, or None if ``header`` isn't one."""
    match = re.fullmatch(r"\[!" + CALLOUT_MARKER + r"((?:\|[^|\]]*)*)\]", header.strip())
    if not match:
        return None
    attrs = {"data-block-type": CALLOUT_BLOCK_TYPE}
    for part in filter(None, match.group(1).split("|")):
        key, _, value = part.partition("=")
        for raw, escaped in reversed(_CALLOUT_ESCAPES):
            value = value.replace(escaped, raw)
        attrs[f"data-{key}"] = value
    return attrs
