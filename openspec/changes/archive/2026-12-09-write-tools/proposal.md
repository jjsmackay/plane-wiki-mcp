# Proposal

## Why

Agents can now read the wiki as markdown but can only write it through the official MCP, which takes whole-body HTML and overwrites the page blind: a page edited in the browser since the agent read it is silently clobbered. Writing needs to accept the markdown the read tools produce, and refuse to overwrite a newer edit.

## What Changes

- `page_create_md`: create a workspace or project page from markdown, optionally nested under a parent or filed in a collection. Works around: the API takes HTML only.
- `page_replace_md`: replace a page's body (and optionally its name) with markdown, only if the page's `updated_at` still matches the value the agent read. Works around: the API has no conditional update, so the tool re-reads and compares before writing. This narrows the overwrite window to the time between that check and the write; it does not close it, because Plane offers no compare-and-set.
- Markdown → editor HTML conversion, the reverse of `markdown-conversion`'s read direction, so read → edit → write keeps content intact (callouts, task lists, tables, raw HTML passthrough).
- Image references are limited to what Plane can honour today: external URLs, and `plane-asset:` ids the page already embeds. Uploading new images is a later change.

## Capabilities

### New Capabilities
- `page-writing`: tools that create pages and replace their content from markdown, with the overwrite guard.

### Modified Capabilities
- `markdown-conversion`: adds the markdown → HTML direction and the round-trip guarantee.

## Impact

- New converter module and write tools; tests including round-trip property tests over the read fixtures.
- New dependency: `markdown-it-py` (CommonMark parser) moves from dev to runtime.
- The tools write to Plane: live verification uses a scratch page, created and archived by the test run.
