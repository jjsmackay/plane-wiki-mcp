# page-writing Specification

## Purpose

Lets an agent create Plane pages and replace their content from markdown without overwriting edits it hasn't seen.

## Requirements

### Requirement: Create page from markdown
`page_create_md` SHALL create a page from a name and markdown body, in the workspace wiki or in a project, and return its id, name and `updated_at`.

#### Scenario: Workspace page
- **WHEN** `page_create_md` is called with a name and markdown and no project
- **THEN** a workspace page is created whose body is the markdown converted to editor HTML

#### Scenario: Nested page
- **WHEN** a `parent_id` is given
- **THEN** the page is created under that parent

### Requirement: Placement options are exclusive
`page_create_md` SHALL refuse a `parent_id` and a `collection_id` together, and SHALL refuse a `collection_id` for a project page, before calling Plane.

#### Scenario: Both given
- **WHEN** both `parent_id` and `collection_id` are passed
- **THEN** the tool fails without creating anything

### Requirement: Replace page body from markdown
`page_replace_md` SHALL replace a page's whole body with the given markdown, and its name when one is given, and return the new `updated_at`.

#### Scenario: Replace
- **WHEN** `page_replace_md` is called with markdown and the page's current `updated_at`
- **THEN** the page body becomes the converted markdown and the response carries the new `updated_at`

### Requirement: Overwrite guard
`page_replace_md` and `page_patch_md` SHALL require the `updated_at` the caller last read, re-read the page before writing, and refuse to write when the page's `updated_at` differs, returning the current value.

#### Scenario: Page changed since it was read
- **WHEN** the page's `updated_at` is newer than `expected_updated_at`
- **THEN** the tool fails without writing, and the error carries the current `updated_at` and tells the caller to read the page again

### Requirement: Locked and archived pages
`page_replace_md` and `page_patch_md` SHALL refuse to write to a locked or archived page.

#### Scenario: Locked page
- **WHEN** the page is locked
- **THEN** the tool fails without writing and says the page is locked

### Requirement: Image references
Write tools SHALL accept external image URLs, and `plane-asset:` ids only when the page already embeds that asset; any other asset id SHALL be refused before calling Plane. A new page SHALL accept no `plane-asset:` ids.

#### Scenario: Asset from another page
- **WHEN** the markdown references a `plane-asset:` id the page does not embed
- **THEN** the tool fails naming the id, without writing

#### Scenario: Kept image
- **WHEN** the markdown keeps a `plane-asset:` id the page already embeds
- **THEN** the write proceeds and the image is kept

### Requirement: Patch a page section from markdown
`page_patch_md` SHALL change one section of a page, leave the rest of the body as stored, and return the page id, name and new `updated_at`. A section is a top-level heading up to the next top-level heading of the same or higher level. Actions: `replace` (body; heading kept), `append` / `prepend` (end / start of body), `insert_before` / `insert_after` (before the heading / after the section), `delete` (heading and body).

#### Scenario: Replace a section body
- **WHEN** `page_patch_md` is called with action `replace`, a section heading and markdown
- **THEN** that section's body becomes the converted markdown, its heading and every other section are unchanged

#### Scenario: Subsections belong to their parent
- **WHEN** an `h2` section contains `h3` headings and is replaced
- **THEN** the `h3` subsections are replaced with it, and the next `h2` or `h1` is untouched

#### Scenario: Delete a section
- **WHEN** action is `delete`
- **THEN** the heading and its body are removed and nothing else changes

#### Scenario: Insert after a section
- **WHEN** action is `insert_after`
- **THEN** the markdown appears after the section's last block and before the next section's heading

### Requirement: Whole-page append and prepend
When no section is given, `page_patch_md` SHALL accept only `append` and `prepend`, adding the markdown at the end or start of the page, and SHALL refuse any other action before calling Plane.

#### Scenario: Append to page
- **WHEN** action is `append` and no section is given
- **THEN** the markdown is added after the page's last block

#### Scenario: Replace without a section
- **WHEN** action is `replace` and no section is given
- **THEN** the tool fails without calling Plane and points to `page_replace_md`

### Requirement: Section matching
The section SHALL be matched by heading text with whitespace collapsed, exactly first and then ignoring case if nothing matches exactly. Only top-level headings count. When several headings match, the caller SHALL pick one by 1-based `occurrence`; without it the tool SHALL fail and say how many matched. When none match, the tool SHALL fail and list the page's headings. Neither failure writes anything.

#### Scenario: No match
- **WHEN** no heading matches the section
- **THEN** the tool fails without writing and lists the page's headings

#### Scenario: Ambiguous heading
- **WHEN** two headings match and no occurrence is given
- **THEN** the tool fails without writing and says two headings match

#### Scenario: Occurrence picks one
- **WHEN** two headings match and occurrence is 2
- **THEN** the second section is patched

### Requirement: Patch markdown is required except for delete
`page_patch_md` SHALL refuse empty markdown for every action but `delete`, and SHALL refuse markdown with `delete`, before calling Plane.

#### Scenario: Delete with markdown
- **WHEN** action is `delete` and markdown is non-empty
- **THEN** the tool fails without calling Plane

### Requirement: Upload an image into a page
`page_image_upload` SHALL upload one image to Plane as an asset bound to the given page and embed it in the page body as an image block, in one call. The image source SHALL be exactly one of an https URL or base64 data. The call SHALL return the asset id, a `plane-asset:<asset-id>` markdown reference and the page's new `updated_at`.

#### Scenario: Upload from data
- **WHEN** `page_image_upload` is called with base64 PNG data and the page's current `updated_at`
- **THEN** the image is uploaded, an image block referencing the new asset is written into the page, and reading the page back shows `![](plane-asset:<asset-id>)`

#### Scenario: Upload from a URL
- **WHEN** `page_image_upload` is called with an https URL that serves a supported image
- **THEN** the image is fetched, uploaded and embedded as above

#### Scenario: Private address refused
- **WHEN** the URL resolves to a private, loopback or link-local address
- **THEN** the call is refused and nothing is uploaded or written

#### Scenario: Kept by later writes
- **WHEN** a later `page_replace_md` or `page_patch_md` keeps the uploaded image's `plane-asset:` reference
- **THEN** the write is accepted, since the page now embeds that asset

### Requirement: Image placement
`page_image_upload` SHALL place the image with the same actions and section matching as `page_patch_md`, except replace and delete: append or prepend to a section or the whole page, or insert before or after a section. With no action given it SHALL append to the end of the page.

#### Scenario: Default placement
- **WHEN** no action or section is given
- **THEN** the image block is the last block of the page

#### Scenario: Into a section
- **WHEN** action is append and section names a heading
- **THEN** the image block goes at the end of that section

#### Scenario: Unknown section
- **WHEN** the section matches no heading
- **THEN** the call is refused, listing the page's headings, and nothing is uploaded

### Requirement: Upload input checks
`page_image_upload` SHALL accept only PNG, JPEG, GIF and WEBP images, identified from the bytes rather than the file name or declared type, up to 5 MB. It SHALL refuse missing or doubled sources, invalid base64, other types and larger files before uploading anything.

#### Scenario: Unsupported type
- **WHEN** the data is an SVG, a PDF or text
- **THEN** the call is refused naming the supported types, and nothing is uploaded

#### Scenario: Too large
- **WHEN** the image is over 5 MB
- **THEN** the call is refused and nothing is uploaded

#### Scenario: Both sources
- **WHEN** both a URL and data are given, or neither
- **THEN** the call is refused before any API call

### Requirement: Upload write guard
`page_image_upload` SHALL apply the same overwrite guard and lock and archive rules as the other write tools, and SHALL check them before uploading.

#### Scenario: Stale page
- **WHEN** `expected_updated_at` doesn't match the page's current `updated_at`
- **THEN** the call is refused, nothing is uploaded, and the page is unchanged

#### Scenario: Locked page
- **WHEN** the page is locked or archived
- **THEN** the call is refused and nothing is uploaded
