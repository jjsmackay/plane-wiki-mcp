# Design

## Context

Write tools already share a guarded read-check-write (`_writable_page`, `_write`) and a section splice (`convert/sections.py`). Image rules accept only asset ids the page already embeds, because a Plane asset belongs to one page and is deleted with it. Upload facts, live-probed on Plane Cloud 2026-12-09:

- `POST /api/v1/workspaces/<slug>/assets/` with `name`, `type`, `size` returns `asset_id` and `upload_data` (a presigned S3 POST: `url` + `fields`). The storage policy pins `Content-Type` and an exact `content-length-range`.
- `entity_type: PAGE_DESCRIPTION` requires `entity_identifier` (the page id); an unknown page gives 404 "Page not found".
- `PATCH .../assets/<id>/` with `is_uploaded: true` confirms (204). `GET .../assets/<id>/` returns `asset_id`, `asset_url`, `asset_name`, `asset_type` only: ownership can't be read back.
- Bound or unbound, an API-uploaded asset referenced by `<image-component src="<id>">` renders in the editor.

## Goals / Non-Goals

**Goals:** add new uploaded images to existing pages; keep the "page embeds its own assets" invariant without server-side state.

**Non-Goals:** images on page create (create the page, then upload); replacing or deleting an asset in place (patch the body; Plane removes orphans); alt text or width (Plane's image block keeps neither through our converters); SVG (scriptable, and not in the official server's image types).

## Decisions

1. **Upload and embed in one call.** Ownership can't be read back from the asset, so a separate upload tool would need server state, or a relaxed image rule that lets any workspace asset id through, which breaks when the owning page is deleted. Embedding in the same guarded write means the page embeds the asset as soon as it exists, and the existing rule covers every later write unchanged. Alternative rejected: an upload-only tool returning an id the caller then writes (two calls, plus a state or rule change).
2. **Bind the asset to the page.** Register with `entity_type: PAGE_DESCRIPTION`, `entity_identifier: <page id>`, and `project_id` for project pages, so the asset is deleted and duplicated with its page like editor uploads. Plane validates the identifier.
3. **Order: everything that can refuse runs before the upload.** Validate arguments and the section action, get the bytes, sniff the type, then read the page through `_writable_page` and dry-run the splice with a placeholder image block. Only then register, upload, confirm, re-read the page (still refusing locked or archived) and splice the real block into the body as it is now, so edits saved during the upload are kept; the image is additive, so nothing the caller saw is lost. A failure after registering leaves at most one asset bound to the page, deleted with it; if the page write fails after the upload, the error names that asset and says the page was not changed.
4. **Sources.** URL: `plane_mcp.attachments.fetch_validated_get` (DNS-pinned, private ranges refused, redirects re-validated, size-capped), the same fetch the official server uses for work item uploads. Data: strict base64 (`validate=True`), whitespace allowed. Limit: the official `UPLOAD_SIZE_LIMIT` (5 MB).
5. **Type from magic bytes.** PNG, JPEG, GIF, WEBP signatures decide the content type; declared types and extensions are ignored. The name defaults to the URL's last path segment or `image`, and its extension is set to match the sniffed type, since Plane serves the file with the registered type.
6. **Upload helper in `assets.py`.** Plane SDK 0.3.3 has no page asset upload, so the helper calls `ctx.client.workspaces._post` / `_patch` (the SDK's authenticated request helpers, used the same way by its own `get_asset`) and posts to storage with `requests` and no Plane auth, as the SDK's work item `upload_from_bytes` does. A contract test pins those private helpers.
7. **Placement reuses `splice`.** Allowed actions: append, prepend, insert_before, insert_after; default append with no section. The image block is the HTML `markdown_to_html` produces for `![](plane-asset:<id>)`.

## Risks / Trade-offs

- [Private SDK helpers] → `_post`/`_patch` may change on an SDK bump; the contract test fails first.
- [The upload can take up to the storage timeout] → handled by re-reading after the upload; the read-to-write window is then as short as for the other write tools.
- [Project pages not live-probed] → binding uses the same endpoint with `project_id`; unit-tested only. If Plane rejects it, the error names the failing step and nothing is written.
- [Base64 in a tool call is large] → 5 MB of image is about 6.7 MB of argument; URL upload is the better path for big images.
