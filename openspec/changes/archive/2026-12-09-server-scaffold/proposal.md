# Proposal

## Why

The page tools need a server to live in before any of them can ship. It has to be reachable from claude.ai as a remote connector and authenticate staff against Plane exactly as the official Plane MCP does, without a second, hand-maintained copy of that OAuth code.

## What Changes

- New Python package `plane_wiki_mcp` with an HTTP entrypoint serving two MCP endpoints: OAuth (`/http/mcp`) for browser clients and Plane API key headers (`/http/api-key/mcp`) for agents and scripts such as the future mirror.
- OAuth, header auth, token storage and the per-request Plane client come from the pinned `plane-mcp-server` package rather than being reimplemented. Plane API limit worked around: none in this change; it only reuses upstream's auth surface.
- Two diagnostic tools: `ping` (version) and `whoami` (authenticated user and bound workspace).
- A stdio mode for local development with `PLANE_API_KEY` + `PLANE_WORKSPACE_SLUG`.
- Docker image and a compose example running beside the official server.

## Capabilities

### New Capabilities
- `server-bootstrap`: how the server is reached and authenticated (transports, endpoints, auth modes, configuration) and the diagnostic tools that prove a connection works.

### Modified Capabilities
- None.

## Impact

- New code under `src/plane_wiki_mcp/`, tests under `tests/`.
- Dependencies: `plane-mcp-server` (exact pin), which fixes `fastmcp` and `plane-sdk` versions.
- Deployment: a new container in the stack that hosts the official server; a Plane OAuth app redirect URI for this server's callback.
