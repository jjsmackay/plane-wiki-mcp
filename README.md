# plane-wiki-mcp

An MCP server for [Plane](https://plane.so) Pages: markdown read/write, safe section edits, page tree export and image handling. It runs alongside the official [plane-mcp-server](https://github.com/makeplane/plane-mcp-server), which covers work items.

Status: design. See `openspec/` for the spec.

## Running

The server runs beside the official Plane MCP, in the same stack, as its own connector. Auth is imported from the official `plane-mcp-server` package, pinned in `pyproject.toml` to the same version as the official image you deploy. Bump both together.

```bash
cp .env.example .env   # fill it in
docker compose -f compose.example.yaml up -d plane-wiki-mcp
```

Endpoints (under `MCP_PATH_PREFIX` if set):

| Path | Auth | For |
|---|---|---|
| `/http/mcp` | Plane OAuth | claude.ai and other browser clients |
| `/http/api-key/mcp` | `Authorization: Bearer <Plane API key>` + `X-Workspace-slug: <slug>` | agents and scripts |

Configuration notes:

- **OAuth callback.** The Plane OAuth app's redirect URIs must include `<PLANE_OAUTH_PROVIDER_BASE_URL><MCP_PATH_PREFIX>/http/auth/callback`. Add it to the official server's app or register a second app.
- **Signing key.** `PLANE_OAUTH_PROVIDER_JWT_SIGNING_KEY` must differ from the official server's.
- **Redis.** Sharing the official server's Redis is fine, on a different DB index (`redis://redis:6379/1`). Without Redis, OAuth state is in memory and lost on restart.
- **Rate limits.** OAuth token checks call Plane on each request, and Plane allows 60 requests a minute per token.

Local development over stdio: `PLANE_API_KEY=… PLANE_WORKSPACE_SLUG=… uv run plane-wiki-mcp stdio`.

## Tools

| Tool | What it does |
|---|---|
| `ping` | Server name and version |
| `whoami` | Authenticated Plane user and bound workspace |
| `page_tree` | Every page in the wiki (grouped by collection) or a project, nested by parent, with `updated_at` |
| `page_read_md` | One page as markdown, with metadata and the images it embeds |
| `page_image_read` | An image embedded in a page, inline or as a short-lived download URL |
| `page_create_md` | Create a page from markdown, under a parent or in a collection |
| `page_replace_md` | Replace a page's body from markdown; refuses if the page changed since you read it |
| `page_patch_md` | Edit one section, found by its heading: replace, append, prepend, insert before or after, or delete; same changed-since-read guard |
| `page_image_upload` | Upload a PNG, JPEG, GIF or WEBP (https URL or base64, up to 5 MB) into a page and embed it where `page_patch_md` would place it; same guard |

Pages are scoped to the workspace wiki unless a `project` (id, identifier or name) is given.

## Markdown conventions

Pages are read and written as CommonMark plus GFM tables, task lists and strikethrough. Markdown from `page_read_md` written back unchanged gives the same page. Plane-specific content:

| Plane | Markdown |
|---|---|
| Uploaded image | `![](plane-asset:<asset-id>)` (read it with `page_image_read`) |
| External image | `![alt](https://…)` |
| Callout | `> [!callout\|emoji-unicode=💡\|background=gray]` then the body, quoted (Obsidian callout syntax) |
| Emoji | the character |
| Table with merged cells or multi-block cells | raw HTML |
| Embeds, mentions, coloured text, anything else | raw HTML, kept intact |

Image width is not kept. Editor bookkeeping attributes (`data-id`, `class`) are dropped from raw HTML. Images are blocks in Plane: an image written mid-paragraph splits the paragraph. Two lists of the same kind in a row switch marker (`-`/`*`, `.`/`)`) so they stay separate. Writes can keep `plane-asset:` images the page already has, or use external URLs. To add a new uploaded image, use `page_image_upload`: it uploads and embeds in one call, so the asset always belongs to the page that shows it.
