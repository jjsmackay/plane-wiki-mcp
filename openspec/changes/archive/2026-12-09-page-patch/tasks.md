## 1. Concurrent-editor probe

- [x] 1.1 Create a scratch page in foxleighmine via the API, open it in the Plane editor in the browser, type an edit without leaving the page
- [x] 1.2 While the editor is open, replace the body via the API; record what the editor shows and what Plane stores after the editor syncs, then delete the page
- [x] 1.3 Record the outcome in `openspec/config.yaml` (move it out of open questions) and in the write tools' docstrings

## 2. Sections

- [x] 2.1 `convert/sections.py`: top-level headings with level and normalised text, section span, match by text (exact then case-insensitive, occurrence), splice for each action
- [x] 2.2 Unit tests: each action, subsection nesting, content before the first heading, whole-page append and prepend, no match lists headings, ambiguous match, occurrence, headings inside containers ignored

## 3. Tool

- [x] 3.1 Extract the lock, archive and `updated_at` guard from `page_replace_md` into a shared helper
- [x] 3.2 `page_patch_md` with argument checks before any Plane call (empty markdown, delete with markdown, section-less actions)
- [x] 3.3 Image rule on the spliced HTML against the page's existing assets
- [x] 3.4 Tool tests for every scenario in the `page-writing` delta, via the fake client
- [x] 3.5 Register with write annotations; update the server tool-count test and README tool list
- [x] 3.6 Extend the opt-in live test: patch a section of the scratch page and read it back
