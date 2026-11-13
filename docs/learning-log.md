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
