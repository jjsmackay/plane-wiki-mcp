# Design

## Context

Builds on `server-bootstrap`: tools are plain `def`, reach Plane through `client.plane()`, and map `HttpError` with `plane_error`. Facts the design rests on (observed on Plane Cloud, 2026-12-09):

- `retrieve_*_page` returns `description_html`; list endpoints return pages with `description_html: null`, so listing is cheap and reading is one call per page.
- Editor HTML is a flat run of top-level block elements, with bookkeeping attributes on every element (`data-id`, `class="editor-…"`, `data-spacing-group`). Emoji are `<span data-type="emoji">`; task items are `li[data-type=taskItem]` with a `label/input` checkbox (checked state in `data-checked` or the input's `checked`) and a `div` body; callouts are `div[data-block-type=callout-component]` with `data-*` icon and background attributes; images are `<image-component src="<asset-id|url>">`.
- Workspace pages carry `collection_id`; collection names come from `collections.list`.

## Goals / Non-Goals

**Goals:**
- Markdown an LLM reads naturally, that also survives being written back (change 3) without silent loss.
- One `page_tree` call answers "what's in the wiki and what changed".

**Non-Goals:**
- markdown → HTML (change 3).
- Caching. Every call reads Plane live; the mirror client does its own change detection from `updated_at`.
- Page content search.

## Decisions

1. **Convert from HTML, not the JSON tree.** HTML is the only writable form, so unknown content can be emitted as raw HTML and written back verbatim. JSON nodes have no writable form. (Recorded as a project rule.)
2. **BeautifulSoup (`html.parser` backend) for parsing.** Pure Python, tolerant of the editor's custom tags. Alternative: stdlib `HTMLParser` with a hand-built tree; rejected as more code for no gain. Alternative: `markdownify`; rejected because its default for unknown tags is to strip them, the opposite of what we need, and overriding that is most of the work anyway.
3. **Converter shape:** a small recursive renderer with a block pass (top-level and container children, joined by blank lines) and an inline pass (text, marks, links, emoji, images, inline fallbacks). Lists indent continuation lines to the item's content column. Per-tag dispatch tables (one for blocks, one for inline) map known tags; everything else falls to the raw-HTML fallback. Plane's HTML vocabulary (tag and attribute names, the bookkeeping-attribute rule, the UUID test, the image reference type, the callout header codec) lives in `convert/plane_html.py`, shared with the markdown → HTML direction in change 3. Parsing uses `multi_valued_attributes=None` so every attribute is a plain string.
4. **Raw-HTML fallback cleaning.** Drop `data-id`, `id` when equal to `data-id`, `class`, `data-spacing-group`; keep everything else. Block fallbacks are emitted on one line (editor HTML has no newlines outside `pre`), so they stay a single CommonMark HTML block. Inline fallbacks emit the open tag, the converted children, and the close tag, which CommonMark parses as inline raw HTML around markdown content.
5. **Callout metadata** uses Obsidian's `[!type|meta]` syntax: `[!callout|key=value|…]`, keys being the element's content `data-*` attributes minus `data-` and minus `block-type`; empty values kept. `%`, `|`, `]` and line breaks in values are percent-escaped. A callout with a non-`data-` content attribute passes through raw. One encode/decode pair in `plane_html.py` keeps the format reversible.
6. **Images:** `plane-asset:<id>` for UUID sources (the same UUID test upstream uses), the URL otherwise; width is dropped. The converter also returns the list of image references so `page_read_md` and `page_image_read` share one parse.
7. **Escaping:** backslash-escape `\ * _ \` [ ] < >` and `~` in text, a `!` ending a text run (it would turn a following link into an image), `|` inside table cells, and a leading `#`, `>`, `-`, `+`, `N.`, or a `-`/`=` rule line at the start of every line of a block, including lines after hard breaks. Link and image destinations with spaces, parentheses or angle brackets go in `<…>`. Slightly noisy, never ambiguous.
8. **Empty paragraphs** (the editor's spacing) are dropped. Inline content sitting directly in a container (list item, plain div) forms one paragraph; an unknown element next to inline content stays inline. Tables carrying formatting attributes (anything but `colwidth` and default `colspan`/`rowspan`/`background`) pass through raw. Images inside raw HTML are still reported.
9. **Scope routing:** `Scope` picks the workspace or project SDK method for each page call, so tools never branch on scope. SDK errors map through one `errors.call` helper.
10. **Project resolution** (`resolve_project`): a UUID is used as is; otherwise list projects (all pages) and match identifier (case-insensitive) first, then name. Several name matches → error listing them.
11. **Tree building:** fetch all pages in scope by following `next_cursor` while `next_page_results`, `per_page=100`. Index by id; attach each page to its parent when the parent is present, else to its group's top level. Sort siblings by name. Archived pages are filtered before linking, so their children surface at the top level (spec: orphaned child).
12. **Images:** reuse upstream's `_download` (bounded streaming fetch of a Plane-issued URL) and `IMAGE_READ_LIMIT` / `READABLE_IMAGE_TYPES` from `plane_mcp`, pinned and covered by the contract test. The asset guard checks the id against the page's images (a lightweight scan, no markdown render) before calling `workspaces.get_asset`, as upstream does for work items. Unsupported type or oversize → error suggesting `as_url`.
13. **Response shapes:** `page_tree` → `{"scope", "groups": [{"collection": {id, name} | null, "pages": [node]}]}` (project scope: one group, collection null); node → `{id, name, updated_at, children}` plus `archived: true` only when set. Lean on purpose: a tree of hundreds of pages must fit in context.

## Risks / Trade-offs

- [Editor HTML shapes we haven't seen (mentions, coloured text, images written by the editor)] → they fall through as raw HTML, so nothing is lost; known-element handling can be added once seen in real pages.
- [`page_tree` on a large workspace is several list calls, and OAuth verification adds calls per request against a 60/min limit] → one tree call is one MCP request; pages per call is 100.
- [Upstream private helper `_download` moves] → contract test fails on the pin bump.
- [Image width lost on read] → accepted; noted in conversion docs.

## Open Questions

- Exact HTML of mentions and coloured text in editor-written pages. Deferrable: the fallback keeps them intact either way.
