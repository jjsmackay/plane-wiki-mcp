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
`page_replace_md` SHALL require the `updated_at` the caller last read, re-read the page before writing, and refuse to write when the page's `updated_at` differs, returning the current value.

#### Scenario: Page changed since it was read
- **WHEN** the page's `updated_at` is newer than `expected_updated_at`
- **THEN** the tool fails without writing, and the error carries the current `updated_at` and tells the caller to read the page again

### Requirement: Locked and archived pages
`page_replace_md` SHALL refuse to write to a locked or archived page.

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
