# STATUS

> Claude: read this + docs/decisions.md at the start of every chat. Update it at the end.

**Current phase:** Day 1 – Setup (complete)
**Last updated:** 2026-11-17

## Done
- Repo skeleton created (folders, AGENTS.md, CLAUDE.md, decisions log, pyproject, CI, placeholder test).
- Added `docs/learning-log.md` (fed by the "explain it to me" Claude chat).
- Added `scripts/check_setup.py` (stdlib only): checks python/git/uv, runs a divider in ngspice,
  benchmarks every Ollama model (tok/s + 3 tool-call tries via the OpenAI-compatible endpoint).
- Added `scripts/mcp_hello.py`: trivial MCP server (SDK v2). Verified with an SDK client in the sandbox.
- Proposed D-006: ngspice via subprocess, not PySpice.
- Added `docs/day1-setup-guide.md`: beginner step-by-step for all remaining Day 1 items.
- Mac set up (2026-11-17): Homebrew uv/ngspice/git/gh, Ollama app, `gh` logged in (with `workflow` scope).
- Private repo https://github.com/Ahmed-Elkhwad/benchagent pushed; CI green.
- `uv sync`, pytest, ruff all pass. Added `.python-version` (3.11) so the local venv matches CI.
- Pulled `qwen3:4b` + `qwen3:8b`; `check_setup.py` all OK; D-004 filled in and accepted.

Day 1 checklist: all items complete (install, repo + CI green, models D-004, MCP D-005, ngspice D-006).

## Next (Week 1) — pluggable agent loop on a simulated divider
- [x] Claude: Week 1 spec written → `docs/specs/week1.md` (Tasks A/B/C, one branch + PR each).
- [x] Codex Task A: ngspice runner + Instrument ABC + SimBackend + divider; ngspice in CI. Merged PR #1 (a89ab6a), 2026-11-17.
  Review notes for Week 2 fault injector: always keep the netlist title line (SPICE eats line 1); "open" via 1G reads ~50 µV, not 0.
- [ ] Codex Task B: LLMBackend + OpenAI-compatible client (httpx) + TOML config.
- [ ] Codex Task C: loop + tools (incl. `submit_diagnosis`) + JSON trace + `benchagent run` CLI.
- [ ] Owner: manual R2=1k fault run with qwen3:8b; trace → `docs/results/week1/`. Claude reviews it.
- Workflow per task: Codex on a branch → `gh pr create` → Claude reviews diff in a new chat → merge.
- Chat hygiene: Day 1 chat closed. Start a fresh "Week 1" chat for PR reviews.

## Open questions
- ~~Laptop specs~~ → MacBook Air, Apple M5, 16 GB (fanless). Models settled in D-004.
- What instruments does the lab have (brand/model)? Needed by Week 5.
- ~~Does Claude Code work on your seat?~~ → Yes (used for the 2026-11-17 setup).

## Blockers
- None.
