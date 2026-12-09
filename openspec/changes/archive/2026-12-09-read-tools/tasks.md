# Tasks

## 1. Conversion (HTML → markdown)

- [x] 1.1 Add `beautifulsoup4` dependency and HTML fixtures under `tests/fixtures/` (editor-shaped: headings with emoji, marks, links, nested lists, task list, blockquote, code with language, hr, simple and complex tables, callout, uploaded and external images, external embed, an unknown inline element, empty paragraphs); verify `uv sync` succeeds
- [x] 1.2 Implement `convert/html_to_md.py` (block and inline passes, lists, task lists, tables, callouts, images, emoji, raw-HTML fallback with attribute cleaning, escaping) returning markdown plus image references; verify golden tests cover every `markdown-conversion` scenario, and a CommonMark render of the escaping test yields the original text

## 2. Lookup helpers

- [x] 2.1 Implement `projects.py` `resolve_project` (UUID passthrough, identifier, name, ambiguity error) and a paginated page-listing helper; verify unit tests for identifier, name, ambiguous name, unknown project and multi-page listing

## 3. Tools

- [x] 3.1 Implement `page_tree` (scopes, collection groups, nesting, orphans, archived filter, sorting); verify unit tests for each `page-reading` tree scenario
- [x] 3.2 Implement `page_read_md` (workspace and project scope, metadata, images, 404 mapping); verify unit tests
- [x] 3.3 Implement `page_image_read` (asset guard, inline via upstream download with type and size checks, `as_url`); verify unit tests for inline, URL, asset-not-in-page (no `get_asset` call), unsupported type and oversize
- [x] 3.4 Register the tools, extend the contract test with `_download`, `IMAGE_READ_LIMIT` and `READABLE_IMAGE_TYPES`, and update the tool registration test; verify the server lists all five tools
- [x] 3.5 Document the tools and the markdown conventions (callouts, `plane-asset:` images, raw HTML passthrough, dropped image width) in the README; verify the README table lists every registered tool
- [x] 3.6 Run `uv run pytest && uv run ruff check . && uv run mypy src`; verify it is clean
