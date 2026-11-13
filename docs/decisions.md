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

**D-004 — Local models** · TBD
- Fill in: hardware, models pulled, tokens/sec, tool-calling reliability.

**D-005 — MCP connectivity** · TBD
- Fill in: does Codex CLI connect to a trivial MCP server? Claude Desktop? Decides Week 6 approach.
- Test server: `scripts/mcp_hello.py` (official SDK v2, `MCPServer`; v1's `FastMCP` import no longer exists).
  Verified in Linux sandbox with an SDK client: lists + calls `measure_voltage`. Still to test from Codex CLI / Claude Desktop on the Mac.

**D-006 — Drive ngspice via subprocess (`ngspice -b`), not PySpice** · 2026-11-11 · proposed
- Why: PySpice is lightly maintained and loads ngspice as a shared library, which often breaks on
  macOS/Homebrew version mismatches. Batch mode + parsing `print` output is ~30 lines, has no extra
  dependency, and works the same on the Mac and in CI (`apt-get install ngspice`).
- Rejected: PySpice (fragile install), ngspice shared-lib via ctypes (more code, same fragility).
- Revisit if: we need transient waveforms at scale and text parsing gets slow or messy (then use `wrdata`).
