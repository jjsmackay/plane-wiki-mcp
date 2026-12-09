## ADDED Requirements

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
