# Learning log

Short entries from the "explain it to me" chat. One entry per concept worth keeping.

Format:
### YYYY-MM-DD — Topic
- 3–5 line summary
- **Files:** related paths

---

### 2026-11-11 — Ollama
- A local server that downloads, runs and serves open-weight LLMs on your laptop (CPU/GPU), at `http://localhost:11434`.
- Exposes an OpenAI-compatible endpoint (`/v1/chat/completions`), so our one hand-written loop can talk to Ollama, Groq, Gemini or OpenRouter by changing only the base URL + model name.
- Models are quantized (e.g. 4-bit) so they fit in RAM. Rule of thumb: a 4-bit model needs roughly 0.6 GB per billion parameters, plus extra for context.
- Ollama only runs the model. Tool calling works by the model emitting a JSON "call this function" message; our loop executes it and sends the result back. Small models do this unreliably, which is what we measure.
- **Files:** `src/benchagent/llm/` (LLMBackend + OpenAI-compatible client), D-001 and D-004 in `docs/decisions.md`

### 2026-11-17 — What the finished project is
- Not a chat app. It's an autonomous agent: you give it a circuit and a step budget, and it measures, reasons, and submits a diagnosis with no human chatting along the way.
- Shipped as 4 pieces: (1) the `benchagent` Python package + CLI, (2) an eval harness that scores agents against injected faults (the core result), (3) an MCP server so Claude/Codex can drive the same instruments, (4) a writeup + demo on real boards.
- Human-in-the-loop mode on real boards: the agent asks you to "probe R12" and you type in the reading. That's the only "chat-like" part.
- **Files:** `src/benchagent/cli.py`, `agent/loop.py`, `eval/`, `docs/results/week1/`, Week 6 in the plan

### 2026-11-18 — Decision records (D-###)
- `D-###` = a numbered entry in `docs/decisions.md`, a lightweight version of what the industry calls an ADR (Architecture Decision Record).
- Each one records: what was chosen, why, what was rejected, and what would make us revisit it. Status is accepted / revisit / superseded.
- Never delete or renumber. If a decision changes, add a new D that supersedes the old one, so the history stays readable.
- Purpose: memory across chats/tools (Claude, Codex), stop re-arguing settled questions, and raw material for the final writeup.
- **Files:** `docs/decisions.md`
