# page-reading Specification

## Purpose

Lets an agent, or a mirror client acting through the agent's tools, see the structure of the Plane wiki and read any page and its images as markdown.

## Requirements

### Requirement: Page scope
Page tools SHALL work on workspace pages when no project is given, and on a project's pages when a project is given by id, identifier or name. An unknown or ambiguous project SHALL be an error listing the candidates.

#### Scenario: Project by identifier
- **WHEN** a tool is called with project `WIKI` and a project has identifier `WIKI`
- **THEN** the tool works on that project's pages

#### Scenario: Ambiguous project name
- **WHEN** a tool is called with a project name that matches two projects
- **THEN** it fails with an error naming both, and makes no other call

### Requirement: Page tree
`page_tree` SHALL return every page in scope as a tree nested by parent, each node carrying id, name, updated_at and children. Workspace scope SHALL group top-level pages by collection, with unfiled pages in their own group.

#### Scenario: Nested pages
- **WHEN** page B's parent is page A
- **THEN** B appears in A's children, not at the top level

#### Scenario: Collections
- **WHEN** the workspace tree is requested and page A is filed in collection "Handbook"
- **THEN** A appears under a "Handbook" group, and pages in no collection appear under an unfiled group

#### Scenario: Orphaned child
- **WHEN** a page's parent is not in the result (archived or out of scope)
- **THEN** the page appears at the top level of its group rather than being dropped

#### Scenario: All pages fetched
- **WHEN** the scope holds more pages than one API page of results
- **THEN** the tree contains all of them

### Requirement: Archived pages excluded by default
`page_tree` SHALL omit archived pages unless `include_archived` is true, in which case archived nodes carry `archived: true`.

#### Scenario: Default
- **WHEN** `page_tree` is called without `include_archived`
- **THEN** no archived page appears

### Requirement: Read page as markdown
`page_read_md` SHALL return a page's body as markdown with its id, name, parent id, collection id, updated_at, locked and archived flags, and the list of images it embeds.

#### Scenario: Read
- **WHEN** `page_read_md` is called for an existing page
- **THEN** it returns the markdown body and the metadata fields, and `updated_at` matches Plane's value

#### Scenario: Images listed
- **WHEN** the page embeds an uploaded image and an external image
- **THEN** `images` lists the uploaded image's asset id and the external image's URL

#### Scenario: Page not found
- **WHEN** Plane returns 404 for the page
- **THEN** the tool fails with a message carrying the status code

### Requirement: Read page image
`page_image_read` SHALL return an image embedded in a page, either inline as image content or, when `as_url` is true, as a fresh download URL with its name and type. It SHALL refuse asset ids the page does not embed.

#### Scenario: Inline image
- **WHEN** `page_image_read` is called with a PNG the page embeds
- **THEN** the tool returns it as image content

#### Scenario: URL
- **WHEN** `as_url` is true
- **THEN** the tool returns the download URL, file name and content type without downloading the file

#### Scenario: Asset not in page
- **WHEN** the asset id is not embedded in the page
- **THEN** the tool fails before asking Plane for the asset

#### Scenario: Unsupported or oversized image
- **WHEN** inline reading is requested for a type other than PNG, JPEG, GIF or WEBP, or a file over the size limit
- **THEN** the tool fails with a message naming the type or limit and suggests `as_url`
