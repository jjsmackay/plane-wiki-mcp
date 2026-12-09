# Proposal

## Why

The only way to change a page today is `page_replace_md`: the agent re-sends the whole body to change one section. On a long page that wastes tokens, and every untouched line is a chance for the agent to drop or mangle content it never meant to edit. Plane's API offers no partial update, so the partial edit has to happen in the tool.

Separately, the design still rests on an untested assumption: that an API write survives a page open in someone's editor. Live tests showed every API update goes through the editor's renderer, which makes this more pressing, not less.

## What Changes

- `page_patch_md`: edit one section of a page, found by its heading, without sending the rest. Actions: replace the section body, append or prepend to it, insert new content before or after it, or delete it. With no section, append or prepend to the whole page. Works around: Plane updates are whole-body only, so the tool reads the current HTML, splices in the converted markdown at the section's place, and writes the whole body back. Untouched sections go back as the HTML Plane stored, not through a markdown round trip.
- The same overwrite guard as `page_replace_md`: the caller passes the `updated_at` it read, and the tool refuses on a mismatch, a locked page or an archived page.
- A live probe of the concurrent-editor question: with the page open in the Plane editor, write through the API and record whether the write survives, is merged, or is overwritten. The result goes into the tool docs and project context.

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `page-writing`: adds section patching, and extends the overwrite guard, lock and archive rules and image rules to it.

## Impact

- `tools/pages_write.py`: new tool, guard logic shared with `page_replace_md`. A new section-splitting helper in `convert/`.
- Server tool count, README tool list.
- Live probe writes a scratch page in the foxleighmine workspace and deletes it.
