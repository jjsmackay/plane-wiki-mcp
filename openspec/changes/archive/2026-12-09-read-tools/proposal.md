# Proposal

## Why

An agent can't work in the wiki without seeing it: the official MCP returns page bodies as editor HTML (often 100 KB+ per page), has no page tree, and can't read images embedded in pages. These tools give the agent, and the mirror client built on them, the wiki as markdown with the metadata needed to detect change.

## What Changes

- `page_tree`: every page in the workspace wiki (grouped by collection) or in one project, nested by parent, with `updated_at` on each node. Works around: the API lists pages flat, one paginated scope at a time, with collections in a separate call.
- `page_read_md`: one page as markdown plus its metadata and the asset ids of its images. Works around: the API returns HTML/JSON only.
- `page_image_read`: an image embedded in a page, returned inline or as a fresh download URL. Works around: the official MCP can only read images in work item descriptions, and Plane's download URLs expire.
- HTML → markdown conversion for Plane's editor output. Elements with no markdown form pass through as raw HTML, so a later write sends them back unchanged.
- Projects can be named by id, identifier or name.

## Capabilities

### New Capabilities
- `page-reading`: tools that list and read pages and their images.
- `markdown-conversion`: how Plane editor HTML maps to markdown (and, in a later change, back).

### Modified Capabilities
- None.

## Impact

- New modules for conversion, project lookup and page tools; new tests and HTML fixtures.
- New dependency: `beautifulsoup4` (HTML parsing).
- Reuses upstream's bounded image download and image limits from `plane-mcp-server`.
