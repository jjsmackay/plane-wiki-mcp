# Tasks

## 1. Project setup

- [x] 1.1 Create `pyproject.toml` (hatchling, Python 3.12+, `plane-mcp-server==0.3.7`, dev group: pytest, pytest-asyncio, ruff, mypy) and `src/plane_wiki_mcp/__init__.py` with `__version__`; verify `uv sync` succeeds and `uv run python -c "import plane_wiki_mcp"` works
- [x] 1.2 Add a contract test asserting every upstream symbol we import exists with the expected type; verify it passes

## 2. Server and transports

- [x] 2.1 Implement `server.py` factories (OAuth, header, stdio) sharing one configure helper, reusing upstream auth and token store; verify a unit test builds each factory with test env and lists the registered tools
- [x] 2.2 Implement `app.py` `create_app()` (Starlette mounts, well-known routes, prefix, combined lifespan, CORS) and `__main__.py` (stdio/http modes, port from `PLANE_WIKI_MCP_PORT`); verify TestClient tests: `/http/mcp` without token returns 401, `/http/api-key/mcp` without key returns 401, protected-resource metadata is served, and prefixed routes resolve under `MCP_PATH_PREFIX`
- [x] 2.3 Verify stdio mode exits with an error naming `PLANE_API_KEY` / `PLANE_WORKSPACE_SLUG` when either is missing (unit test)

## 3. Diagnostic tools

- [x] 3.1 Implement `ping` and `whoami` in `tools/diagnostics.py`; verify unit tests with the SDK's `users.get_me` mocked, including the Plane-error path carrying the status code

## 4. Packaging and docs

- [x] 4.1 Add `Dockerfile` (uv, non-root, `python -m plane_wiki_mcp http`) and `compose.example.yaml` showing this server beside the official one with a separate Redis DB; verify `docker build` succeeds if Docker is available, otherwise record that it was not run
- [x] 4.2 Add `.env.example` and a README "Running" section covering env vars, the separate signing key and Redis DB, and the OAuth callback URL; verify every env var read in code appears in `.env.example`
- [x] 4.3 Run the quality sweep `uv run pytest && uv run ruff check . && uv run mypy src`; verify it is clean
