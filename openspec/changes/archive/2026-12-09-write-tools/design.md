# Design

## Context

Change 2 converts editor HTML to markdown. This change adds the reverse and two write tools. Plane accepts `description_html` only, replaces the whole body on update, and has no conditional write.

## Goals / Non-Goals

**Goals:** markdown written back produces the same blocks the read produced; no blind overwrites; no asset references Plane can't honour.

**Non-Goals:** section-level patching (change 4), image upload (change 5), reparenting (not in the API), moving pages between collections.

## Decisions

1. **Parser:** markdown-it-py in CommonMark mode with tables and strikethrough, raw HTML enabled. CommonMark is what the read side escapes against, so the two directions agree on what every character means.
2. **Editor shapes via token rewriting, not HTML post-processing.** A core rule rewrites the token stream before rendering; render rules emit the editor's wrappers. Raw HTML blocks are separate tokens, so nothing the user wrote as raw HTML is touched.
   - Paragraphs are never hidden, so tight list items still hold `<p>`, as the editor requires.
   - Table cells wrap their inline content in `<p>`.
   - A bullet list whose every item starts with `[ ]` or `[x]` becomes a task list: `ul[data-type=taskList]`, items `li[data-type=taskItem][data-checked]` holding the editor's `<label><input type=checkbox><span></span></label><div>…</div>`. A list with only some items marked stays a bullet list (Plane has no mixed lists).
   - A blockquote whose first line decodes as a callout header becomes `div` with the decoded attributes; the header line (and the blank quoted line after it) is dropped from the body.
   - Image tokens render as `<image-component src>`, with `plane-asset:<id>` turned back into the bare id.
3. **Images are blocks.** `image-component` is a block node in Plane, so the same core rule splits any paragraph holding a markdown image into paragraph / image / paragraph, dropping empty halves. An image inside a link, emphasis or raw inline HTML (`<u>`, `<span>`) stays inline, since splitting there would break the wrapper; so does one in a heading (Plane never produces either). No HTML post-processing: everything happens on tokens.
8. **Read-side adjustments the round trip needed:**
   - Two lists of the same kind in a row would merge into one list in CommonMark (and a bullet list followed by a task list would turn the tasks into literal `[x]` text), so the second switches marker: `-` ↔ `*`, `.` ↔ `)`.
   - CommonMark starts an HTML block at a custom tag (`external-embed-component`) only when the open tag ends its line, so raw custom elements are emitted as `<tag …>` newline content `</tag>`. Standard block tags (`div`, `table`) are unchanged.
   - Raw HTML never contains a blank line (which ends a CommonMark HTML block): the second newline of a pair is written as `&#10;`, and newlines in attribute values likewise. Blocks holding `script`/`style`/`textarea` or comments are left alone, since entities aren't decoded there. Plain wrapper divs share their parent's list-marker state.
   - Every `|` in a rendered table cell is escaped (code, alt text, link destinations, raw attributes): GFM splits cells on it everywhere. Asset ids are lowercased in `ImageRef`, so both directions spell them the same.
   - Hard breaks render as `<br>` with no newline after, which would otherwise read back as a leading space.
4. **Guard is check-then-write.** `page_replace_md` re-reads the page, compares `updated_at` (as datetimes, so `Z` vs `+00:00` doesn't matter), then writes. Plane offers no compare-and-set, so a write landing between the check and the update can still be lost. The window is one round trip, not the agent's whole thinking time. Locked and archived pages are refused at the same point.
5. **Image validation before any write.** Every `image-component` src in the output (from markdown images and raw HTML alike) that is an asset id must already be embedded in the page being written. New pages accept none. A `plane-asset:` URL that isn't a UUID fails conversion itself (`ImageRef.from_markdown_url`, the inverse of the read side's `markdown_url`). External URLs pass. Both checks run before any API call on create, and before the page read on replace.
6. **Create placement:** `parent_id` or `collection_id`, not both; `collection_id` is workspace-only. Checked before calling Plane. `access` takes `public`/`private` and maps to Plane's 0/1.
7. **Routing:** `Scope` gains `create_page` and `update_page` through the same `_route` helper.

## Risks / Trade-offs

- [Check-then-write race] → documented in the tool description; closed properly only when Plane adds conditional updates (makeplane/plane#8598).
- [Normalisation] → an image inside a paragraph (which Plane itself never produces) becomes its own block; emoji spans come back as plain characters; image `width` is dropped. Markdown is stable across round trips even where HTML isn't byte-identical.
- [Concurrent live editor session] → unverified whether an open editor overwrites an API write (open question in config). Live test pending an API key.
