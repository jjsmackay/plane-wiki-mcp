# Tasks

## 1. Upload helper

- [x] 1.1 `assets.py`: sniff image type from bytes; load bytes from base64 or an https URL via the official SSRF-guarded fetch, with the 5 MB limit
- [x] 1.2 `assets.py`: three-step upload bound to a page (register with `PAGE_DESCRIPTION` + page id, and `project_id` for project pages; storage POST; confirm), errors naming the failed step
- [x] 1.3 Unit tests: each type signature, unsupported types, size limit, base64 errors, URL fetch errors, register/upload/confirm payloads and failures

## 2. Tool

- [x] 2.1 `page_image_upload` in `tools/pages_write.py`: argument checks, guard, placement dry run, upload, splice, write; returns asset id, markdown reference and page summary
- [x] 2.2 Register with write annotations; update the server tool list test
- [x] 2.3 Unit tests for every spec scenario: data and URL upload, private address, kept by later writes, default and section placement, unknown section, type/size/source refusals, stale, locked and archived (nothing uploaded on any refusal)
- [x] 2.4 Contract test: the SDK request helpers the upload uses still exist

## 3. Docs and live check

- [x] 3.1 README: tool row, image notes (uploading now supported)
- [x] 3.2 `openspec/config.yaml`: replace the asset-rendering open question with the probe result
- [x] 3.3 Live test: upload a PNG into the scratch page, read it back, fetch it with `page_image_read`
