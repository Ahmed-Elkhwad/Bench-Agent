# Decisions

Format: **ID — title** · date · status (accepted / revisit / superseded)
Why · alternatives rejected · what would make us revisit.

---

**D-001 — Hand-written tool loop over an OpenAI-compatible chat API** · 2026-11-11 · accepted
- Why: one loop works with Ollama, Groq, Gemini, OpenRouter; full control over traces; no framework lock-in.
- Rejected: LangChain/LangGraph (hides the loop we're studying), provider-specific SDKs.
- Revisit if: tool-call formats differ enough across providers that the adapter grows past ~150 lines.

**D-002 — Safety enforced in the instrument layer, tests written by hand first** · 2026-11-11 · accepted
- Why: the LLM is untrusted; limits must hold no matter what the agent asks for.
- Rule: coding agents may not edit `safety/` or `tests/safety/`.

**D-003 — Non-LLM baseline diagnoser** · 2026-11-11 · accepted
- Why: gives every accuracy/measurement number a reference point at zero cost.

**D-004 — Local models: `qwen3:4b` (small) + `qwen3:8b` (mid)** · 2026-11-17 · accepted
- Measured with `scripts/check_setup.py`:
  - Hardware: Darwin arm64, Apple M5, 16 GB RAM
  - qwen3:8b: 23.1 tok/s, tool calls 3/3 correct, 5.4 s/call
  - qwen3:4b: 44.4 tok/s, tool calls 3/3 correct, 4.3 s/call
- Why: both call tools reliably on the smoke test; 4b is ~2x faster for iteration, 8b is the quality reference.
- Note: qwen3 emits a `<think>…</think>` block even with `ollama run --think=false`; the client must strip it
  or disable thinking via the API.
- Revisit if: tool-call accuracy drops on real scenarios, or the fanless laptop throttles on long eval runs
  (fallback `llama3.1:8b`).

**D-005 — MCP connectivity: both Codex CLI and Claude Desktop work** · 2026-11-17 · accepted
- Test server: `scripts/mcp_hello.py` (official SDK v2, `MCPServer`; v1's `FastMCP` import no longer exists).
  Answers initialize / tools/list / tools/call over stdio (checked in sandbox and on the Mac).
- **Codex CLI 0.169.0 ✅** Registered with
  `codex mcp add benchagent-hello -- /opt/homebrew/bin/uv run --with "mcp>=2,<3" "<repo>/scripts/mcp_hello.py"`;
  `codex exec` called `measure_voltage` → `v(out) = 2.5 V`. Org policy forces `approval: on-request`, so
  non-interactive runs cancel tool calls unless approvals are handled.
- **Claude Desktop ✅** Custom stdio servers allowed on the Enterprise seat; tool listed and called → 2.5 V.
  Config: `claude_desktop_config.json` → `mcpServers.benchagent-hello`, uv absolute path `/opt/homebrew/bin/uv`.
- Week 6 implication: both are viable frontier clients. Neither is a clean batch runner (approval prompts),
  so plan the 20-scenario subset as interactive small batches, and log each run's trace through the server
  itself so results don't depend on copying chat transcripts.
- Revisit if: org policy changes, or approval prompts make 20 scenarios too slow (then consider a paid API key).

**D-006 — Drive ngspice via subprocess (`ngspice -b`), not PySpice** · 2026-11-17 · accepted
- Why: PySpice is lightly maintained and loads ngspice as a shared library, which often breaks on
  macOS/Homebrew version mismatches. Batch mode + parsing `print` output is ~30 lines, has no extra
  dependency, and works the same on the Mac and in CI (`apt-get install ngspice`).
- Rejected: PySpice (fragile install), ngspice shared-lib via ctypes (more code, same fragility).
- Revisit if: we need transient waveforms at scale and text parsing gets slow or messy (then use `wrdata`).

**D-007 — `qwen3:8b` preset raises `max_tokens` to 8192 and `timeout_s` to 600** · 2026-11-18 · accepted
- Why: the first real Task C run (PR #3) exhausted the default 1024-token budget on `<think>` reasoning
  alone, twice, ending `no_diagnosis` with no tool calls made. `RunConfig` defaults (1024 / 120s) are
  unchanged; this only affects `configs/ollama-qwen3-8b.toml`.
- Rejected: lowering reasoning effort via prompt changes (keeps v1 prompt untouched, scoped to config).
- Revisit if: qwen3:4b or future models show the same truncation (give them their own override rather
  than raising the shared default), or 8192 still isn't enough on more complex scenarios.
