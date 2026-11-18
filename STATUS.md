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
- [ ] Claude: write the Week 1 spec (interfaces, file list, tests) so Codex has a precise task.
- [ ] Codex: ngspice runner (subprocess, D-006) + divider netlist; test reads v(out)=2.5 V. Add ngspice to CI.
- [ ] Codex: `LLMBackend` + OpenAI-compatible client (config: base URL, model; strip `<think>`, see D-004).
- [ ] Codex: tool loop with `get_netlist()`, `measure_voltage(node)`; JSON trace per run.
- [ ] You: inject one fault by hand, run with qwen3:8b, save the trace. Claude reviews it.

## Open questions
- ~~Laptop specs~~ → MacBook Air, Apple M5, 16 GB (fanless). Models settled in D-004.
- What instruments does the lab have (brand/model)? Needed by Week 5.
- ~~Does Claude Code work on your seat?~~ → Yes (used for the 2026-11-17 setup).

## Blockers
- None.
