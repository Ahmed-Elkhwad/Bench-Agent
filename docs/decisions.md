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
- 2026-11-19: extended to `configs/ollama-qwen3-4b.toml` (same 8192 / 600 s) before the first 4b runs (guide Part 7).
  Same model family with the same `<think>` habit; the 1024 default would make the first comparison a budget test, and
  Week 3 needs both presets on equal terms.

**D-008 — Fault modelling: open = 1 GΩ in series with one pin, short = 1 mΩ across two pins** · 2026-11-17 · accepted (2026-11-18)
- Why: real gaps / zero-ohm links make ngspice's matrix singular. The values are extreme enough to look like a real
  open/short on a DMM (an open node reads ~µV, not 0, which is realistic).
- Rule: fault helper parts (`ROPEN_*`, `RSHORT_*`) and nodes (`*_open*`) must never be visible to the agent;
  `SimBackend` only exposes the reference's probe nodes/elements.
- Revisit if: a circuit with high-impedance nodes makes 1 GΩ not "open enough". Checked at acceptance: `opamp_noninv`
  has `RIN 10Meg`, still 100× below 1 GΩ, and op-amps are never fault targets.

**D-009 — Generated scenarios are committed to git (seed 0, generator_version 1)** · 2026-11-17 · accepted (2026-11-18)
- Why: freezes the exam so Week 3+ results are comparable and reproducible by others; files are small text.
- Determinism is checked by a pytest (generate twice → byte-identical), not by a CI `git diff`, because ngspice
  versions differ between macOS and Ubuntu; stored floats are rounded to 4 significant figures.
- Revisit if: the suite grows past a few MB.

**D-010 — Baseline = fault-dictionary diagnoser (simulate every catalog fault, match measurements)** · 2026-11-17 · accepted (2026-11-18)
- Why: stronger than "measure every node and flag deviations" (which can't name a component). A weak baseline would
  flatter the agent. Its known advantages (full fault list, measures every node) and weakness (needs a complete fault
  model — unavailable on real boards) give the agent a clear story: same accuracy, fewer measurements, works without
  the catalog.
- Rejected: node-deviation heuristic only (too weak to be a meaningful reference).
- Revisit if: it is ~100% on everything and makes accuracy comparisons uninformative — then report measurements and
  non-DC-visible scenarios as the main comparison.
- 2026-11-19: revisit case hit (60/60). Week 3 headline metrics set in D-015.

**D-011 — Agent tools stay frozen during Week 2** · 2026-11-17 · accepted (2026-11-18)
- Why: `measure_current` / `capture_waveform` are implemented in the `Meter` / `Scope` roles (D-012), but exposing them to the agent is a
  Week 3 one-variable experiment; adding them now would mix two changes.
- Revisit: Week 3 planning.
- 2026-11-19: Week 3 planning done. The tools are exposed as an experiment in spec Task C (D-016); the `dc` tool set keeps the
  frozen behaviour.

**D-012 — Split `Instrument` into three roles: `PowerSupply`, `Meter`, `Scope`, grouped in a `Bench`** · 2026-11-17 · accepted
- Why: the real lab has separate boxes (supply, DMM, scope), possibly from different brands. One `Instrument` class
  would force one Python object to talk to three devices. With roles, each real device gets its own small backend
  (+ per-model SCPI driver in Week 5), and brands can be mixed freely.
- Shape: `PowerSupply.set_supply(volts, current_limit)`, `PowerSupply.set_output(enabled)`;
  `Meter.measure_voltage(node)`, `Meter.measure_current(element)`; `Scope.capture_waveform(node, t_stop, t_step)`.
  `Bench(meter, supply=None, scope=None)` — only the meter is required, so a lab without a scope still works.
- Sim: `SimBackend` implements all three roles on **one** object, because all three "boxes" are clipped onto the
  same simulated circuit (changing the supply must change what the meter reads). `sim_bench(...)` returns a
  `Bench` whose three fields point at that one object.
- `set_output` added now (not in the original 4 methods) because Week 5 safety needs "supply off at start and on
  error"; adding it later would change the interface after real backends exist.
- Safety (Week 5): the protected layer wraps each role separately (e.g. a safe supply wrapping a `PowerSupply`).
- Rejected: keep one `Instrument` (fails as soon as two brands are on the bench); one class per brand+model at the
  role level (driver tables are enough, less code).
- Revisit if: a device does two roles (e.g. a supply with a built-in meter) — it then simply implements both ABCs.

**D-013 — One `PowerSupply` object = one supply output channel** · 2026-11-18 · proposed (decide at Week 5 planning)
- Context: the lab supply is a 3-channel Keysight EDU36311A (CH1 6 V/5 A, CH2 + CH3 30 V/1 A, isolated).
- Why: the bench config picks the channel (e.g. "EDU36311A CH2"), so the `PowerSupply` interface needs no
  `channel` argument and a single-output supply from another brand fits the same ABC.
- Consequence: `led_driver` (V1 + VCTL) and `opamp_noninv` (V1 + VSIG) need **two** `PowerSupply` objects, but
  D-012's `Bench` has a single `supply` field. Week 5 must change `Bench`, e.g. to supplies keyed by the netlist's
  source name (`{"V1": ch2, "VCTL": ch3}`). Sim is unaffected until then.
- Revisit: Week 5 planning, together with the per-model SCPI drivers.

**D-014 — Scoring: a healthy board accepts only `none`; a hidden fault also accepts `none`** · 2026-11-19 · accepted
- Healthy truth (`fault.type == "none"`): only a `none` diagnosis is correct. Its `indistinguishable_from` list is
  ignored — naming a fault with no evidence is a false alarm, and some healthy boards match up to 12 faults
  (regulator-009), so accepting them would reward always guessing a fault.
- Faulty truth with `dc_visible == false`: `none` is also correct (a DC-only diagnoser cannot see the fault, and
  `none` is never listed in `indistinguishable_from`). The true fault and its listed equivalents stay correct too.
- Component matching (`eval/scoring.py`): refs with a digit (`R2`, `Q1`) always count; letter-only words count only if
  they are fault targets of the scenario's circuit (`RL`, `RB`, `RLED`, `RF`, `RG`), so "resistor R2" scores correctly.
- Consequence: "accuracy" means DC equivalence, not unique recovery — the baseline's 60/60 includes 16 answers that are
  correct only via these rules (`docs/results/week2/README.md`). Week 3 should report exact-label accuracy alongside.
- Revisit if: non-DC tools are given to the agent (Week 3+, D-011) — hidden faults then become visible, and accepting
  `none` should depend on which tools were available.

**D-015 — Week 3 metrics, dev subset and iteration model** · 2026-11-19 · accepted
- Metrics (D-010 revisit: baseline is at 100%): report **scored acc.** (D-014) and **exact acc.** (injected fault only)
  side by side, plus **tool-call rate** (runs with ≥ 1 parsed tool call), diagnosed rate, mean measurements vs the
  baseline's, **meas. ratio** on correct runs, wall time and tokens. Overall accuracy gets a Wilson 95% interval.
- Suite: the frozen 60 stay the exam for claims. `scenarios/dev-v1.txt` (15 = 3 per circuit, chosen by hand: 3
  healthy, 4 of the 7 hidden faults, every fault type, the 3 Week 2 Part 7 scenarios) is for iteration only, and
  claims are never made on it. Growing the suite (new generator_version) is deferred to Week 4.
- Iteration model: qwen3:8b with thinking stays the default. Spec Task B tests 4b/8b × thinking on/off on the dev
  subset. Rule: use the fastest arm with tool-call rate ≥ 14/15 and scored acc. no more than 2 below 8b-think.
  Outcome: _fill in after Task B_.
- Rejected: hosted free-tier models for iteration (rate limits, not local; maybe later as a frontier comparison);
  growing the suite now (5–17 h per 8b config at ~2–7 min per scenario).
- Revisit if: the dev subset and full-60 results disagree on the direction of an effect (then the subset is
  unrepresentative), or a run takes so long that the full 60 doesn't fit overnight.

**D-016 — Expose `measure_current` + `capture_waveform` as tool set `full`; tool-aware scoring** · 2026-11-19 · proposed (accept before Task C)
- Experiment: prompt v2 (v1 with "measuring node voltages" → "taking measurements with the tools") × tool set
  `dc` vs `full`, qwen3:8b, all 60. v2 is needed so the prompt is the same in both arms. v1 results stay valid as-is.
- Waveform results are resampled to 21 points so a long capture can't flood the context. `X*` instances are hidden
  from `measure_current`.
- Scoring: with `full` tools, `none` on a faulty board is correct only if the fault is invisible to `full` tools,
  computed by `eval/visibility.py` with a fixed window (10 ms / 10 µs). `indistinguishable_from` stays DC-based in both
  arms (lenient), so exact acc. is the identification metric.
- A full-tool fault-dictionary baseline is added, so the agent isn't compared only with a DC-blind reference (D-010).
- Rejected: changing v1 in place (breaks comparability with Week 2/Part 7); recomputing `indistinguishable_from` for
  full tools (would change the frozen suite or need a new generator_version; deferred with suite growth to Week 4).
- Revisit if: the fixed window is clearly wrong for a circuit (report it, don't tune per circuit to make faults appear).
