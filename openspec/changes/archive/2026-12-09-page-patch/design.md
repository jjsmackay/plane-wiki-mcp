# Design

## Context

`page_replace_md` already does the guarded read-check-write (lock, archive, `updated_at`, image ids). Live testing showed Plane re-renders an updated body through its editor, adding default attributes; the read converter now ignores them. The converters work on `description_html` only. See proposal.md for why.

## Goals / Non-Goals

**Goals:**
- Section edits that cost the agent only the section's markdown.
- Untouched sections written back as stored, not re-derived from markdown.
- One guard implementation for both write tools.
- An answer to the concurrent-editor question, recorded where agents and maintainers see it.

**Non-Goals:**
- Patching inside containers (a heading in a callout or list is not a section).
- Find-and-replace on text, or line-range edits.
- A section read tool. `page_read_md` returns the headings; a section read can come later if token cost demands it.
- Closing the check-then-write window. Plane has no compare-and-set.

## Decisions

1. **Splice HTML, not markdown.** The tool parses the stored HTML, finds the section among top-level nodes, converts only the new markdown to HTML, and splices it in. Alternative: convert the whole page to markdown, patch the text, convert back. Rejected: every untouched block would take a round trip through both converters, so a converter gap anywhere on the page would damage content the agent never touched. With the splice, a converter gap can only affect the content being written.
2. **Section = top-level heading to the next top-level heading of the same or higher level.** Matches how people read an outline and how Plane's editor folds headings. Content before the first heading is not addressable by name; whole-page `prepend` covers it.
3. **Heading match: exact, then case-insensitive, `occurrence` to disambiguate.** Exact text avoids surprising fuzzy hits. Headings with markup match on their text. A heading path ("A > B") was considered and dropped: `occurrence` handles duplicates without a separator that heading text could contain.
4. **Action enum over separate tools.** One tool with `replace | append | prepend | insert_before | insert_after | delete` keeps the tool list short and the guard in one place. `section=None` means the whole page and allows only `append` and `prepend`; whole-page replace stays `page_replace_md`.
5. **Shared guard.** Extract the lock, archive and `updated_at` checks from `page_replace_md` into one helper both tools call. The image rule is checked on the new content against the assets the page already embeds, so the patch can reference existing images and nothing else. Untouched sections need no check: splicing can drop images but never add one.
6. **Section logic lives in `convert/sections.py`**, pure functions over HTML (find headings, compute spans, splice), so it is unit-tested without the tool or the fake client.
7. **Concurrent-editor probe is manual and recorded, not a test.** It needs a real browser session with the page open. Run it once via the browser against foxleighmine: create a scratch page, open it in the editor, type, write via the API, then read back both what the editor shows and what Plane stores. Record the outcome in `openspec/config.yaml` and in the write tools' docstrings. The tool's shape does not depend on the answer: if the editor wins, the docs warn and there is nothing the API can do about it.

## Risks / Trade-offs

- [Editor re-render after patch changes untouched sections' attributes] → Expected and harmless: the read converter already ignores editor defaults, and the same happens with `page_replace_md`.
- [Top-level whitespace or stray text nodes between blocks] → Kept with the section they fall in; the splice works on nodes, not offsets.
- [Open editor overwrites the API write] → Probe answers it; if true, document it in the tool description so agents warn users. No code fix exists on our side.
- [Heading text changes between read and patch] → The `updated_at` guard refuses the write first.
