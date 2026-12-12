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

**D-015 — Week 3 metrics, dev subset, iteration model, context window** · 2026-11-19 · accepted
- Metrics (D-010 revisit: baseline is at 100%): report **scored acc.** (D-014) and **exact acc.** (injected fault only)
  side by side, plus **tool-call rate** (runs with ≥ 1 parsed tool call), diagnosed rate, mean measurements vs the
  baseline's, **meas. ratio** on correct runs, tokens, tok/s and wall time. Wilson 95% intervals on overall accuracy;
  paired comparisons with an exact McNemar test (`benchagent compare`).
- Suite: the frozen 60 stay the exam for claims. `scenarios/dev-v1.txt` (15 = 3 per circuit, chosen by hand: 3
  healthy, 4 of the 7 hidden faults, every fault type, the 3 Week 2 Part 7 scenarios) is for iteration only, and
  claims are never made on it.
- Context window: Ollama runs with `OLLAMA_CONTEXT_LENGTH=16384`. Evidence: in Week 2 Part 7 the two failing 4b runs
  used 6,812 and 6,317 tokens on step 1 (over a 4096 default), the one success used 3,638, and every Week 1 8b step was
  under 4096. So "4b is not viable" may have been a context overflow. The runner records the context length and warns
  below 16384. 16k ≈ +2 GB of KV cache for 8b, which fits in 16 GB; don't go to 32k.
- Cache key covers everything that defines a run: DUT + circuit files, config, Ollama model digest, prompt + sha,
  tool schemas, loop constants, repeat index. `--repeat 1` gives an independent sample for the noise floor.
- Iteration model: qwen3:8b with thinking stays the default. Spec Task B tests 4b/8b × thinking on/off on the dev
  subset, plus a repeat of 8b-think. Rule: qualify with tool-call rate ≥ 14/15 and **exact** acc. no more than 2 below
  8b-think (scored acc. gives 7 of 15 dev scenarios away for `none`); pick the fastest by mean completion tokens ÷ the
  model's D-004 tok/s (wall time is skewed by thermal throttling on later arms). If the repeat flips more than 2
  scenarios, the margin is noise: prefer 8b-think.
  Amended 2026-11-19 (owner, after Task B's first attempt stopped): local `qwen3:4b` is Qwen3-4B-Thinking-2507
  (thinking-only), so "4b no-think" can't be a switch. B3 uses `qwen3:4b-instruct` (Instruct-2507, same base, 45.1
  tok/s ≈ D-004's 44.4) instead; B2 vs B3 is read as thinking vs instruct fine-tune, not a pure thinking effect. Thinking
  off for 8b = `"reasoning_effort": "none"` (top-level `"think": false` is ignored by Ollama's `/v1` endpoint). Week 2
  Part 7 and the Part 1 re-check ran the thinking-2507 model too; their conclusions stand. Rejected: dropping B3 (the
  fastest candidate would go untested).
  Outcome (2026-12-03): owner ran all 5 arms on `scenarios/dev-v1.txt` (`docs/results/week3/dev-*`). Winner:
  **`qwen3:4b-instruct` (B3)**.
  - Noise floor: the 8b-think repeat (`dev-8b-think-r1`) flipped 0/15 scenarios vs the first run (identical
    correct/incorrect pattern; only wall time drifted) — 8b-think's exact acc. 3/15 is a solid baseline, not noise.
  - Qualifiers (tool-call rate ≥ 14/15, exact acc. no more than 2 scenarios below baseline): `4b-think` (exact
    5/15, tool-call 15/15, but 1 llm_error on `regulator-004` after a single ~1108s call — near the 600s timeout,
    fragile); `4b-instruct` (exact 3/15, tool-call 15/15, 0 errors); `8b-nothink` (exact 2/15, tool-call 15/15,
    0 errors — passes the gate but only by 1 scenario).
  - Speed (completion tokens ÷ D-004 tok/s, so thermal throttling on later arms doesn't skew it): 4b-instruct
    ≈12.5 s, 8b-nothink ≈10.5 s (tied within noise); 4b-think ≈216 s, 8b-think ≈526 s (an order of magnitude slower).
  - Tie-break (4b-instruct vs 8b-nothink): 4b-instruct wins on every other axis — scored acc. 0.533 vs 0.4, exact
    acc. 0.2 vs 0.133, meas. ratio 0.78 (fewer measurements than the baseline) vs **1.75** (8b-nothink takes *more*
    measurements than the dumb fault-dictionary baseline — disabling thinking made 8b less efficient, not just
    less chatty).
  - Decision: `qwen3:4b-instruct` becomes the fast iteration model; `qwen3:8b` (thinking on) stays the quality
    reference for Task C's full-60 runs. `8b-nothink` and `4b-think` are not carried forward — nothink regresses
    measurement efficiency below baseline, and 4b-think's accuracy is attractive but the near-timeout error needs
    more timeout headroom before it can be trusted, not a tool-set/prompt change.
  - Revisit if: Task C's full-60 run on 4b-instruct disagrees with this 15-scenario read, or a second llm_error
    shows up on 4b-think elsewhere (would argue for raising its timeout rather than discarding the arm).
- Deferred to Week 4 planning (pick at most two; suite growth first): growing the suite (new generator_version), a
  second reminder or other loop/prompt changes for 4b, the `/no_think` prompt suffix, hosted free-tier models,
  supply-current readback as its own tool. Cut from Week 4: the planned "stronger reminder" tweak, unless Task B still
  shows text-only tool calls at 16k context.
- Rejected: hosted models for iteration now (rate limits, not local); growing the suite now (5–17 h per 8b config).
- Revisit if: the dev subset and full-60 results disagree on the direction of an effect, or a full run no longer fits
  overnight.

**D-016 — Tool sets `dc` / `scope` / `full`; tool-aware scoring; tool-matched baselines** · 2026-11-19 · accepted
- Experiment: prompt v2 (v1 with "measuring node voltages" → "taking measurements with the tools"), qwen3:8b, all 60,
  three arms: `dc`, `scope` (+ `capture_waveform`), `full` (+ `measure_current`). v2 keeps the prompt identical across
  arms. v1 results stay valid as-is.
- Why split `scope` from `full`: on a real board a scope probe is as easy as a DMM probe, but in-line current means
  cutting the circuit. `scope` is the result that carries over to the real bench (Week 5/6).
- Waveforms are resampled to 21 points. `X*` instances are hidden from `measure_current`. A tool set that needs a
  missing bench role fails before the run. Agent tools check types only; limits stay in the backend / `safety/`.
- Scoring: `score_tool_aware` uses equivalents and visibility computed at run time for the arm's tool set
  (`eval/visibility.py`, fixed 10 ms / 10 µs window), never written into the frozen suite. D-014 scored acc. and exact
  acc. are reported alongside, so Week 2 numbers stay comparable.
- Tool-matched fault-dictionary baselines (`scope`, `full`) are added; measurement ratios are reported against both the
  DC baseline and the tool-matched one (D-010: don't compare only against a DC-blind reference).
- Real-hardware note (no Week 3 code): in the sim, `capture_waveform` is a power-on step. On the real bench that means
  supply output off → arm the scope → output on, all through the safety-wrapped `PowerSupply`. That is a power cycle
  per capture, so Week 5 must decide whether the agent may trigger it and how often.
- Rejected: changing v1 in place (breaks comparability with Week 2/Part 7); rewriting `indistinguishable_from` in the
  scenario files (would break D-009).
- Revisit if: the fixed window is clearly wrong for a circuit (report it; don't tune per circuit to make faults appear).
