# Design

## Context

Greenfield repo. The official `plane-mcp-server` (PyPI, MIT) already solves Plane OAuth on top of FastMCP's `OAuthProxy`, verifies API keys from headers, stores OAuth state in Redis, and builds a per-request `PlaneClient` from the access token. Its package pins `fastmcp` and `plane-sdk` exactly. See proposal.md for why we reuse rather than copy.

## Goals / Non-Goals

**Goals:**
- Same auth behaviour as the official server, driven by the same environment variable names, so one env file pattern serves both containers.
- A route layout that mirrors upstream (`/http/mcp`, `/http/api-key/mcp`) so operators recognise it.

**Non-Goals:**
- SSE transport (upstream keeps it only for backward compatibility).
- Any page tool (changes 2 and 3).
- Gateway composition with the official tools.

## Decisions

1. **Take auth from upstream's own factories.** Build `plane_mcp.server.get_oauth_mcp(base_path)` / `get_header_mcp()` and pass their `.auth` to our FastMCP instances, so provider construction and env wiring are upstream's code, not a copy. Also reused: `PlaneLoggingMiddleware` and `CoerceArguments`, `get_plane_client_context` / `current_workspace`, and the JSON log formatter and user-context filter. Alternative: construct `PlaneOAuthProvider` ourselves or vendor ~400 lines. Rejected: either drifts silently from the deployed official server on a pin bump. Cost: one throwaway upstream FastMCP per transport at startup.
   - Importing `plane_mcp.__main__` (for the log formatter) applies upstream's JSON logging to the `fastmcp` logger at import time. That is the behaviour we want, so it is imported only in HTTP mode.
2. **Exact pin `plane-mcp-server==0.3.7`.** Bumped deliberately together with the official image tag. `fastmcp` and `plane-sdk` are not declared directly; they come through that pin, and a contract test asserts the symbols we import still exist.
3. **Starlette app with two mounts**, modelled on upstream `__main__.main()`: OAuth app at `<prefix>/http`, header app at `<prefix>/http/api-key`, OAuth well-known routes at the root, both FastMCP apps in `stateless_http=True` mode with a combined lifespan. The ASGI app is built by a `create_app()` function so tests can drive it with Starlette's `TestClient` without starting uvicorn.
4. **Port `PLANE_WIKI_MCP_PORT`, default 8212** (upstream uses 8211), so both can run on one host without a clash.
5. **Redis isolation by DB index, not code.** `build_token_store()` reads `REDIS_URL`; operators give this server a different DB (`redis://redis:6379/1`). Documented, not enforced. Alternative: a key-prefix wrapper around the store. Rejected: more code for something configuration already solves.
6. **Own `jwt_signing_key`.** `PLANE_OAUTH_PROVIDER_JWT_SIGNING_KEY` must differ from the official server's. Tokens are audience-bound to each server's URL anyway; separate keys stop any cross-acceptance if that ever regressed.
7. **Tool registration pattern**: one module per tool group under `plane_wiki_mcp/tools/`, each exposing `register(mcp)`. `server.py` builds three FastMCP instances (oauth, header, stdio) through one helper. Tools that call plane-sdk are plain `def`: the SDK is synchronous, and FastMCP runs sync tools in a worker thread, so one slow Plane call never stalls other requests. Tools reach Plane only through `plane_wiki_mcp.client.plane()`, the single seam tests patch.
8. **whoami** calls `client.users.get_me()` and merges `current_workspace()` (slug from the token's claims, or env in stdio mode).

## Risks / Trade-offs

- [Upstream refactors an imported symbol] → contract test fails on the pin bump; the pin means production can't change underneath us.
- [Upstream pins an old FastMCP] → accepted; we move when they move.
- [OAuth verification calls Plane twice per request (`/users/me`, app installation) and Plane rate-limits to 60/min per token] → inherited from upstream; note in README. Revisit if page tools hit the limit.
- [Building upstream's servers registers upstream's tools on throwaway instances] → small one-off startup cost, and two misleading "advertising 33 tools" log lines at startup; those instances are never mounted. Accepted over copying the provider wiring.
- [`PLANE_OAUTH_PROVIDER_BASE_URL` with a trailing slash yields `//http` in the resource URL] → same as upstream, which owns that wiring; documented in `.env.example`.

## Migration Plan

New service. Deploy: build image, add the compose service beside the official one, add this server's OAuth callback (`<PLANE_OAUTH_PROVIDER_BASE_URL>/http/auth/callback`) to the Plane OAuth app or register a second app, add the connector in claude.ai. Rollback: remove the service and connector.

## Open Questions

- Whether one Plane OAuth app accepts a second redirect URI. Either answer works; it only changes which client id goes in this server's env.
