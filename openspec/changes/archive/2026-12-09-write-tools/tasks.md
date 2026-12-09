## 1. Conversion

- [x] 1.1 `convert/md_to_html.py`: markdown-it setup, core rule (paragraphs, task lists, callouts), render rules (cells, task items, images), image-block split
- [x] 1.2 Unit tests per shape: paragraphs in list items and cells, task lists, mixed lists, callouts with escapes, code language, images in paragraphs, raw HTML passthrough
- [x] 1.3 Round-trip tests: fixtures HTML → md → HTML → md stable; md → HTML → md stable for a hand-written sample

- [x] 1.4 Read-side fixes the round trip exposed: adjacent-list marker switch, custom raw blocks start an HTML block, hard break rendering

## 2. Write tools

- [x] 2.1 `Scope.create_page` / `Scope.update_page`
- [x] 2.2 `page_create_md` with placement and access checks
- [x] 2.3 `page_replace_md` with `updated_at`, lock and archive guard
- [x] 2.4 Image reference validation shared by both tools
- [x] 2.5 Fake client create/update; tool tests for every scenario in `page-writing`
- [x] 2.6 Register tools with write annotations; update server tool-count test and README tool list
- [x] 2.7 Opt-in live test (marked `live`): create a scratch page, read, replace, stale-replace refused, archive
