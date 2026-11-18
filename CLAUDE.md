# CLAUDE.md — same rules as AGENTS.md (keep the two in sync)

## Project
An LLM agent that diagnoses faults in electronic circuits. It calls tools (measure voltage, read netlist, …)
against an `Instrument` interface whose backend is either an ngspice simulation or a real SCPI instrument.
An eval harness scores diagnoses against ground-truth injected faults.

## HARD RULES
1. **Never modify anything in `src/benchagent/safety/` or `tests/safety/`.** Never delete, skip, xfail, or loosen a safety test.
   If a change seems to require it, stop and explain why in your reply instead.
2. Safety limits are enforced in the instrument layer, below the agent. The agent/LLM code must never bypass `safety/`.
3. Every PR keeps `uv run pytest` and `uv run ruff check .` passing.
4. Don't add dependencies without saying why in the PR description.

## Architecture (src/benchagent/)
| Module | Responsibility |
|---|---|
| `llm/` | `LLMBackend` interface + OpenAI-compatible client (Ollama, Groq, Gemini, OpenRouter). URL + model from config. |
| `agent/` | Hand-written tool-calling loop. Emits a JSON trace of every step. |
| `instruments/` | `Instrument` ABC (`measure_voltage`, `measure_current`, `capture_waveform`, `set_supply`); `SimBackend` (ngspice), later `VisaBackend` (PyVISA). |
| `safety/` | Voltage/current caps, command allowlist, dry-run, e-stop, supply-off-on-start/error. Wraps every backend. **Protected.** |
| `circuits/` | Test circuit netlists + expected node values. |
| `faults/` | Fault injector (short, open, wrong value, swapped part). Writes ground truth per scenario. |
| `eval/` | Runs scenarios × models × prompts, caches results, scores them. Includes the non-LLM baseline diagnoser. |

Other folders: `scenarios/` (generated, seeded), `traces/` (run outputs, git-ignored), `docs/decisions.md`, `docs/results/`.

## Lab instruments
The real bench is listed in `docs/lab-instruments.md` (models, interfaces, SCPI manuals, limits). Read it before
writing any real-instrument code. Currently (models still to be confirmed from labels): Keysight EDU36311A
triple-output supply, EDU34450A DMM, DSOX1202A scope, EDU33210-series waveform generator, all SCPI over USB/LAN.
One `PowerSupply` object = one supply output channel. Never hard-code instrument limits outside `safety/`.

## How to run
```bash
uv sync --extra dev        # install
uv run pytest              # all tests
uv run pytest tests/safety # safety tests only
uv run ruff check . && uv run ruff format --check .
```

## Conventions
- Python 3.11+, type hints, small pure functions, dataclasses for scenario/trace records.
- Deterministic: anything random takes a seed.
- Tests live in `tests/` mirroring `src/benchagent/`.

## Claude-specific
- Start each chat by reading `STATUS.md` and `docs/decisions.md`; end by updating `STATUS.md`.
- Challenge the user's decisions when there's a better option; log accepted decisions in `docs/decisions.md`.
