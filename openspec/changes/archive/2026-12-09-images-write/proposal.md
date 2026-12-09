# Proposal

## Why

Write tools can keep a page's existing images or point at external URLs, but they can't add a new uploaded image. A wiki mirror or an agent writing documentation needs to put diagrams and screenshots into a page as Plane assets, so they live in Plane, render without a third-party host and are deleted with the page. The official MCP has no asset upload, and Plane's API has no "upload an image into a page" call: an image is a separate asset, uploaded in three steps, then referenced from the body by id.

## What Changes

- `page_image_upload`: upload one image to a page and embed it in the body, in one guarded call. The image comes from an https URL (fetched through the official server's SSRF-guarded fetch) or from base64 data. Placement uses `page_patch_md`'s actions and section matching, defaulting to the end of the page. Works around: Plane's upload is register (name, size, type) then a presigned storage POST then a confirm PATCH, and a page body can only be replaced whole, so the tool runs the three steps, binds the asset to the page (`entity_type` `PAGE_DESCRIPTION`), and splices an `image-component` into the body the same way a patch does. Returns the asset id and its `plane-asset:` markdown reference, and the page's new `updated_at`.
- Same guards as the other write tools: `expected_updated_at`, locked and archived pages refused. Bad input (no source or two, bad base64, unsupported type, over 5 MB, unknown section) is refused before anything is uploaded.
- The existing image rule is unchanged: writes accept `plane-asset:` ids the page already embeds. Because the upload embeds the image in the same call, later writes can keep it.
- Live-probed (2026-12-09): API-uploaded assets render in the editor whether or not they're bound to the page; binding needs `entity_identifier` set to the page id. The open question in project context is closed.

## Capabilities

### New Capabilities

None.

### Modified Capabilities
- `page-writing`: adds image upload into a page.

## Impact

- `tools/pages_write.py`: new tool, reusing the write guard and the section splice. New `assets.py` helper for the three-step upload.
- `openspec/config.yaml` project context: probe result replaces the open question.
- Server tool count, README tool list and image notes, live test.
- Live test uploads a small PNG into its scratch page, which is deleted afterwards (and its assets with it).
