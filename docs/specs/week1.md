# Week 1 spec — pluggable agent loop on a simulated divider

Goal: a small local model (qwen3:8b via Ollama) diagnoses a hand-injected fault in a simulated voltage
divider by calling tools, and every run writes a JSON trace.
Read `AGENTS.md` first. All hard rules apply (never touch `safety/` or `tests/safety/`).

Work is split into three tasks (A, B, C), each one branch + one PR. Do only the task you're asked to do.

---

## Key design rules (apply to all tasks)

1. **Reference vs DUT.** The agent sees the *reference* netlist (the intended design). The simulator runs the
   *DUT* netlist (device under test, i.e. the faulty board). They are different files. `get_netlist()` must
   never return the DUT netlist, because that would hand the agent the answer.
2. **No network or LLM in unit tests.** Use a scripted fake backend. Real-Ollama tests carry the marker `ollama`
   and are deselected by default.
3. **Deterministic.** temperature 0 and a fixed `seed` in config. No randomness in Week 1.
4. **Errors go back to the model, not up the stack.** Bad tool name, bad JSON args, or unknown node becomes a
   tool result `{"error": "..."}` and gets recorded in the trace. The loop keeps going.
5. **Safety.** No safety code this week. Tools take an `Instrument`; in Week 5 the protected safety
   layer will wrap it. The agent must only ever talk to the `Instrument` it's given.

---

## Task A — ngspice runner, Instrument interface, SimBackend, divider circuit

Files:
- `src/benchagent/instruments/base.py` defines `class Instrument(ABC)` with abstract methods
  `measure_voltage(node: str) -> float`, `measure_current(element: str) -> float`,
  `capture_waveform(node: str, t_stop: float, t_step: float) -> list[tuple[float, float]]`,
  `set_supply(volts: float, current_limit: float) -> None`. Put a docstring with units on each.
- `src/benchagent/instruments/ngspice.py` holds pure functions plus one subprocess call (decision D-006, no PySpice):
  - `run_op(netlist: str, timeout: float = 30) -> dict[str, float]` returns DC operating-point node voltages,
    keyed by lowercase node name, ground `"0"` included as 0.0.
  - How: strip any existing `.control … .endc` and the final `.end`, then append
    `.control / op / print all / .endc / .end`. Write to a temp file and run `ngspice -b <file>`.
    Parse `name = value` lines into node voltages. Ignore branch currents (`#branch`).
  - Raise `NgspiceError` (with the last ~20 lines of output) if ngspice is missing, times out, exits non-zero,
    or no voltages are parsed.
  - **Verify the real `print all` output format on this machine before writing the parser.** Save a real
    output sample as a test fixture.
- `src/benchagent/instruments/sim.py` defines `SimBackend(Instrument)`:
  - `__init__(self, dut_netlist: str)`. It simulates lazily on the first measurement and caches the result.
  - `measure_voltage(node)` is case-insensitive and rounds to 4 significant figures (like a DMM).
    An unknown node raises `UnknownNodeError` listing the valid nodes.
  - The other three methods raise `NotImplementedError("Week 2")`.
- `src/benchagent/circuits/divider.cir` is the reference netlist: `V1 in 0 DC 5`, `R1 in out 10k`,
  `R2 out 0 10k`, with a title comment line. No `.control` block. It must be included as package data.
- `src/benchagent/circuits/__init__.py` provides `load_reference(name: str) -> str` (reads `<name>.cir` from the package).

Tests (`tests/instruments/`):
- Parser unit tests on the saved fixture (no ngspice needed).
- Real-ngspice tests: the healthy divider gives `out` = 2.5. A DUT with R2 = 1k gives `out` ≈ 0.4545.
  A DUT with R1 open (modelled as 1G) gives `out` ≈ 0. An unknown node raises. Mark these `ngspice`.
  If ngspice is missing, skip them, **except** when env `REQUIRE_NGSPICE=1` is set, in which case fail.
- CI (`.github/workflows/ci.yml`): add `sudo apt-get update && sudo apt-get install -y ngspice` before
  tests, and set `REQUIRE_NGSPICE: "1"` on the pytest step.
- `pyproject.toml`: register pytest markers `ngspice` and `ollama`, and set `addopts = "-m 'not ollama'"`.

Done when: `uv run pytest` and ruff pass locally and in CI, with the ngspice tests actually running in CI.

---

## Task B — LLMBackend + OpenAI-compatible client + config

Files:
- `src/benchagent/llm/base.py`:
  - dataclasses `ToolCall(id, name, arguments_json: str)`, `ChatResponse(content: str, reasoning: str | None,
    tool_calls: list[ToolCall], prompt_tokens: int | None, completion_tokens: int | None, latency_s: float,
    raw: dict)`.
  - `class LLMBackend(ABC)` with `chat(messages: list[dict], tools: list[dict]) -> ChatResponse`.
- `src/benchagent/llm/openai_compat.py` defines `OpenAICompatBackend(LLMBackend)`:
  - POSTs to `{base_url}/chat/completions` with `model`, `messages`, `tools`, `temperature`, `seed`,
    `max_tokens`. Adds `Authorization: Bearer <key>` only if `api_key_env` is set and that env var exists.
  - Thinking models: if `content` contains `<think>…</think>`, move that text into `reasoning` and strip it
    from `content`. Also accept a separate `reasoning` / `reasoning_content` field if the server sends one.
  - Missing `tool_call.id` gets a generated id like `call_<n>`.
  - HTTP errors or timeouts raise `LLMError` with status and body (truncated).
  - Dependency: `httpx` (justify it in the PR: timeouts, and `MockTransport` for tests). Accept an optional
    `transport` argument so tests can inject `httpx.MockTransport`.
- `src/benchagent/config.py` defines `@dataclass RunConfig(base_url, model, api_key_env: str | None = None,
  temperature=0.0, seed=0, max_tokens=1024, timeout_s=120.0, max_steps=15)` and `load_config(path) -> RunConfig`
  using stdlib `tomllib`. Unknown keys raise a clear error.
- `configs/ollama-qwen3-8b.toml` and `configs/ollama-qwen3-4b.toml` use `base_url = "http://localhost:11434/v1"`.
  The 8b preset sets `max_tokens = 8192` and `timeout_s = 600.0`: the Task C real run showed
  thinking consumed the default 1024-token budget before any tool call. RunConfig defaults stay unchanged.

Tests (`tests/llm/`, all offline via MockTransport):
- A plain text reply gets parsed.
- A tool-call reply gets parsed (including arguments as a JSON string).
- A `<think>` block is stripped into `reasoning`.
- A missing id gets generated.
- A 500 error raises `LLMError`.
- The auth header is present or absent according to config.
- One `ollama`-marked test does a real tool call against local Ollama.

---

## Task C — agent loop, tools, JSON trace, CLI

Files:
- `src/benchagent/agent/prompts/system_v1.txt` (prompts are versioned files, since Week 3 varies them):
  ```
  You are an electronics debugging assistant. A board was built from the reference netlist below, but it
  has exactly one fault (a short, an open, a wrong component value, or swapped parts), or possibly none.
  Find it by measuring node voltages and comparing them with what the reference design should produce.
  Use the tools. Take only the measurements you need. When confident, call submit_diagnosis exactly once.
  ```
- `src/benchagent/agent/tools.py` contains the tool schemas (OpenAI `tools` format) and their implementations:
  - `get_netlist()` returns the **reference** netlist text.
  - `measure_voltage(node: str)` returns `{"node": "out", "volts": 2.5}` via the given `Instrument`;
    an unknown node returns `{"error": ..., "valid_nodes": [...]}`.
  - `submit_diagnosis(component: str, fault_type: "short"|"open"|"wrong_value"|"swapped"|"none",
    explanation: str)` ends the run. (Why a tool and not free text: it gives Week 3 scoring structured output.)
- `src/benchagent/agent/loop.py` defines `run_agent(backend, instrument, reference_netlist, config,
  prompt_version="v1") -> Trace`:
  - The conversation is `[system, user("Diagnose this board.")]`. Each step makes one `backend.chat` call, then
    executes every tool call in order, appending the assistant message (with `tool_calls`) and one `tool`
    message per call (with `tool_call_id`).
  - Stop when `submit_diagnosis` is called (status `diagnosed`), or after `max_steps` (`max_steps`), or after
    2 consecutive replies with no tool calls (`no_diagnosis`). After the first such reply, append the user
    message "Use a tool, or call submit_diagnosis if you are done."
  - An `LLMError` stops the run with status `llm_error`, and the trace is still saved.
- `src/benchagent/agent/trace.py` has the dataclasses `Step` and `Trace`, plus `save_trace(trace, dir) -> Path`.
  The file is `traces/<UTC timestamp>_<model>_<run_id8>.json`. Contents:
  - `run_id`, `started_at`, `ended_at`, `prompt_version`, the full system prompt text, config (never the API key),
    the reference netlist, the DUT netlist file path and its sha256.
  - Per step: assistant content, reasoning, tool calls, tool results, tokens, latency.
  - At the end: `status`, `diagnosis` (or null), `totals` {steps, measurements, prompt_tokens,
    completion_tokens, wall_s}.
- `src/benchagent/cli.py` plus a `[project.scripts] benchagent = "benchagent.cli:main"` entry point, using argparse:
  `benchagent run --config configs/ollama-qwen3-8b.toml --circuit divider --dut <path.cir> [--out traces]`.
  It prints a one-screen summary (status, diagnosis, steps, measurements, tokens, time) and the trace path.

Tests (`tests/agent/`, offline using a scripted `FakeBackend` that returns preset `ChatResponse`s):
- Happy path: get_netlist → measure out → submit; status `diagnosed`, 1 measurement.
- Bad JSON args are reported back as an error and the loop continues.
- An unknown tool name is reported back.
- An unknown node returns the valid nodes.
- `max_steps` is reached.
- Two text-only replies give `no_diagnosis`.
- An `LLMError` gives `llm_error`.
- The trace JSON round-trips and contains no API key.
- `get_netlist` returns the reference, not the DUT (use different netlists to check).

---

## Manual run (owner, after Task C)
1. Copy `divider.cir` to `scenarios/manual/divider_r2_1k.cir` and change R2 to `1k`. (Model an open as `1G`
   and a short as `1m`; real gaps make the simulator fail.)
2. `uv run benchagent run --config configs/ollama-qwen3-8b.toml --circuit divider --dut scenarios/manual/divider_r2_1k.cir`
3. Copy the trace to `docs/results/week1/` (because `traces/` is git-ignored) and commit it. This is the Week 1 deliverable.
