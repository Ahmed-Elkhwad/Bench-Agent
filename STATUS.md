# STATUS

> Claude: read this + docs/decisions.md at the start of every chat. Update it at the end.

**Current phase:** Day 1 – Setup (in progress)
**Last updated:** 2026-11-11

## Done
- Repo skeleton created (folders, AGENTS.md, CLAUDE.md, decisions log, pyproject, CI, placeholder test).
- Added `docs/learning-log.md` (fed by the "explain it to me" Claude chat).
- Added `scripts/check_setup.py` (stdlib only): checks python/git/uv, runs a divider in ngspice,
  benchmarks every Ollama model (tok/s + 3 tool-call tries via the OpenAI-compatible endpoint).
- Added `scripts/mcp_hello.py`: trivial MCP server (SDK v2). Verified with an SDK client in the sandbox.
- Proposed D-006: ngspice via subprocess, not PySpice.
- Added `docs/day1-setup-guide.md`: beginner step-by-step for all remaining Day 1 items.

## Next (Day 1) — run on the Mac
- [ ] Install Homebrew deps: `brew install uv ngspice git` and the Ollama app.
- [ ] `git init`, create GitHub repo, push. Confirm CI goes green.
- [ ] `uv sync --extra dev`, `uv run pytest`, `uv run ruff check .` (commit `uv.lock`).
- [ ] Pull models, run `uv run python scripts/check_setup.py`, paste summary into D-004.
- [ ] MCP smoke test from Codex CLI and Claude Desktop using `scripts/mcp_hello.py`; record in D-005.
- [ ] Accept or reject D-006.

## Open questions
- Laptop specs (RAM, chip)? `check_setup.py` prints them. Decides which models are viable.
- What instruments does the lab have (brand/model)? Needed by Week 5.
- Does Claude Code work on your seat? If not, CLAUDE.md is only read by Cowork chats.

## Blockers
- None.
