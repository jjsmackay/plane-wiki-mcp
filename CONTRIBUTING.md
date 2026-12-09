# Contributing

Bug reports, ideas and pull requests are welcome.

## Scope

This server covers Plane **Pages** only: the workspace wiki, project pages, collections and page images. Work items, cycles, modules and the rest belong in the official [plane-mcp-server](https://github.com/makeplane/plane-mcp-server).

Plane's public API limits what any page tool can do: bodies are replaced whole as HTML, there is no block-level patch, and a page can't be reparented. `openspec/config.yaml` lists what's been verified. A tool may work around a limit, but it must say so in its description and never pretend the API does something it doesn't.

## How changes are made

Design lives in [OpenSpec](https://github.com/Fission-AI/OpenSpec). Anything beyond a small fix starts as a change proposal, not as code.

1. **Small fixes** (typos, an obvious bug, a test gap): open a PR directly.
2. **Anything else** (a new tool, changed tool behaviour, a new dependency): open an issue first, or open a PR containing only the proposal under `openspec/changes/<change-name>/`. Code follows once the proposal is agreed.
3. When a change ships, its spec deltas are synced into `openspec/specs/` and the change is archived in the same PR.

Read `openspec/config.yaml` before proposing anything. It holds the design thesis, the verified API facts and the per-artifact rules.

OpenSpec CLI 2.3 or later: `npm install -g @fission-ai/openspec` (the bare `openspec` package on npm is an unrelated squat). The OpenSpec skills are committed in `.agents/skills/`. Editors that don't read that folder, such as Claude Code, need links: run `openspec init --tools <your-tool>` once after cloning (the links are gitignored). Don't edit files in `.agents/skills/` by hand; `openspec update` overwrites them.

## Development

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run ruff check .
uv run mypy src
```

- **Tooling:** uv + hatchling. No setuptools, no `requirements.txt`, no Node in the Python build.
- **Tests:** the default sweep never touches a live Plane. `plane-sdk` uses `requests`, so mock at the SDK method level, not the HTTP layer.
- **Live tests** are opt-in (`-m live`) and need your own Plane API key and a workspace you're happy to write to. They must create their own pages and clean up after themselves.
- **Markdown conversion:** every new block type gets a round-trip test (Plane JSON → md → editor HTML). Unknown blocks must survive the round trip, not be dropped.
- **Read-modify-write tools** check `updated_at` before writing and refuse on a mismatch. Never overwrite a concurrent edit silently.
- **Code lifted from upstream** keeps its MIT attribution in a file header.

Never commit API keys, workspace slugs or page content from a real workspace. Use `.env` locally (gitignored) and synthetic fixtures in tests.

## Commits and pull requests

- [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`, `spec:` (OpenSpec-only changes).
- One change per PR. PRs are squash-merged, so the PR title becomes the commit message. Write it as a conventional commit.
- Link the OpenSpec change or issue in the PR description.
- Tests, ruff and mypy pass.

## AI-assisted contributions

Welcome, and this project is built that way. Conditions:

- You've read and understood every line you submit, and you can answer review questions about it yourself.
- Say in the PR description that AI tools were used, and for what.
- Claims about Plane's API behaviour are backed by a test or a live check, not by what a model says the API does.

## Reporting bugs

Include the tool name, the arguments (minus anything sensitive), what you expected and what happened. For conversion bugs, attach the page's JSON body (`description_json`) with real content replaced by placeholder text.

Security issues: use [GitHub's private vulnerability reporting](https://github.com/jjsmackay/plane-wiki-mcp/security/advisories/new), not a public issue.

## Licence

By contributing you agree your work is released under the project's [MIT licence](LICENSE).
