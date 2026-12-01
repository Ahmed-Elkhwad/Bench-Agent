# STATUS

> Claude: read this + docs/decisions.md at the start of every chat. Update it at the end.

**Current phase:** Week 3 in progress (Part 1 done; Task B code merged; owner runs the 5 dev arms (guide Part 3)).
**Last updated:** 2026-12-01 (Week 3 Task B code merged, PR #13)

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
- [x] Codex Task B: LLMBackend + OpenAI-compatible client (httpx) + TOML config. Merged PR #2 (51c085d),
  2026-11-18. Reviewed by Claude: verified in a worktree (51 passed, 1 deselected `ollama` test; ruff
  clean), matches spec point-for-point. Note for Task C: `chat()` opens a new httpx.Client per call —
  reuse one across the agent loop's steps instead of reconnecting each time.
- [x] Codex Task C: loop + tools (`get_netlist`/`measure_voltage`/`submit_diagnosis`) + JSON trace +
  `benchagent run` CLI. Merged PR #3 (37455b9), 2026-11-18. Reviewed by Claude: verified in a worktree
  (68 passed, 1 deselected `ollama` test; ruff clean; `uv build` succeeds and the wheel contains the
  prompt file + `benchagent` entry point). Matches spec point-for-point (stop conditions, tool-error-to-
  model handling, trace schema, `get_netlist` never leaks the DUT). Non-blocking note for later:
  `AgentTools.execute`'s final `except Exception` is broad — fine per the "errors go back to the model"
  rule, just worth remembering if a real bug ever needs separating from a model mistake.
- [x] Owner: manual R2=1k fault run with qwen3:8b — done as part of PR #3, not a separate step.
  `scenarios/manual/divider_r2_1k.cir` (R2=1k) + trace `docs/results/week1/20261118T013044549094Z_qwen3_8b_7446f001.json`.
  Result: qwen3:8b correctly diagnosed `R2 wrong_value` (measured out=0.4545V vs 2.5V expected) in 3 steps,
  2 measurements, 1263 prompt + 2807 completion tokens, 123.3s wall time. This was the Week 1 deliverable.

**Week 1 complete.** All three tasks + the manual run are merged to `main`; CI green on every push.

## Next (Week 2) — Instrument interface + fault injector + 5 circuits + baseline
- [x] Claude: spec `docs/specs/week2.md` (Tasks A–D) + beginner walkthrough `docs/week2-guide.md` written 2026-11-17.
- [x] Claude: D-012 accepted 2026-11-17 (owner request) — split `Instrument` into `PowerSupply`/`Meter`/`Scope`
  + `Bench`. Spec Task 0 added to `docs/specs/week2.md`; guide Part 2b has the Codex prompt. Task B now also
  implements `set_output`.
- [x] Owner + Claude: D-008…D-011 all accepted 2026-11-18 (guide Part 2).
- [x] Codex Task 0: role split refactor (no behaviour change). Merged PR #4 (e407a8a), 2026-11-18. Reviewed by
  Claude: 72 passed, 1 deselected; ruff clean; no safety files touched; matches spec point-for-point
  (`Instrument` removed with no alias, `sim_bench` shares one object, CLI monkeypatch moved to `cli.sim_bench`).
- [x] Planning docs (spec, guide, D-008…D-013, lab instruments) merged to `main` via PR #5 (194cad4), 2026-11-18.
  All merged branches deleted (local + remote); only `main` remains.
- [x] Codex Task A: circuit library (5 circuits + .toml metadata) + SimBackend probe-node restriction. Merged PR #6
  (4a99d8a), 2026-11-18. Reviewed by Claude: 95 passed, 1 deselected (15 ngspice tests pass); ruff clean; no safety
  files or deps touched; netlists verbatim from spec, no model changes; all simulated values near hand estimates
  (led col 0.088 vs ≈0.1 is normal saturation). `probe_elements` accepted but inert (Task B). Note for Task D:
  `[expected]` has ~7 sig figs but `measure_voltage` rounds to 4, so scoring/baseline must compare with a tolerance.
  Worktree + branch removed.
- [x] Codex Task B: SimBackend measure_current / capture_waveform / set_supply / set_output + `probe_elements`.
  Merged PR #7 (aeb1c39), 2026-11-18. Reviewed by Claude: 109 passed, 1 deselected; ruff clean; no safety files or
  deps touched; `current_limit` stored, not enforced. Verified: I(R1)=0.25 mA, out=5.0 V at 10 V, off→0/on restores,
  I(V1) positive (delivering), LED I(D1)=13.5 mA, regulator I(DZ1)=−6.39 mA (reverse, correct), RC waveform 63% at
  0.905 ms (τ≈0.909). Waveforms via `wrdata`. Spec gap accepted: ngspice has no scalar current for `X` instances, so
  `measure_current("X1")` raises. Worktree + branch removed.
  Notes for Week 3 (when `measure_current` is exposed to the agent, D-011): (1) op-amp behavioural model draws output
  current from ground, not `vcc`, so `opamp_noninv` supply current reads `-0.0` and RL faults are invisible there —
  sim-to-real item for Week 6; (2) `X1` is listed as a valid element but always raises — hide it; (3)
  `capture_waveform` runs an extra DC sim just to probe-check (harmless).
- [x] Codex Task C: fault catalog + injector + `gen-scenarios`. Merged PR #8 (92c23a7), 2026-11-19. Reviewed by Claude:
  148 passed, 1 deselected; ruff clean; no safety files or deps touched; regenerated suite is byte-identical to the
  committed `scenarios/generated/` (seed 0: 60 scenarios, 48 DC-visible, 0 catalog sim failures). Review fix in the PR:
  scenario ids leaked the fault type (`-000` always healthy, types round-robin), so selected scenarios are now
  shuffled with the seeded rng before numbering. Suite is now frozen per D-009 (changes need a new generator_version).
  Notes for Task D: (1) for non-DC-visible scenarios, "no fault" is not in `indistinguishable_from` — scorer must
  accept it; (2) `probes_match` scales the 1% by its second argument, so indistinguishability isn't symmetric;
  (3) regulator lists are long (e.g. 12 alternatives) because 1% of ~5 V = 50 mV — read regulator accuracy with care.
- [x] Codex Task D: scoring + fault-dictionary baseline + `run --scenario`. Merged PR #9 (b48258f), 2026-11-19.
  Reviewed by Claude. 201 passed, 1 deselected; ruff clean; CI green; no
  safety/scenario/dep changes. Baseline 60/60 (48/48 DC-visible, 12/12 non-DC-visible), 192 measurements, ~1.5 s.
  Prompt fixes applied: circuit name from the scenario id (truth.json opened only after `run_agent`), baseline gets
  no truth, healthy truth accepts only `none`, non-DC-visible truth also accepts `none`. Review fix pushed (9a980aa):
  the component regex treated any word starting with "r" as a ref, so "resistor R2" scored wrong; letter-only refs
  now count only if they are fault targets of the circuit (scorer reads `truth["circuit"]`).
  Notes for Week 3: (1) baseline is 100% → per D-010, compare the agent on measurements, not accuracy;
  (2) divider R1×10 ≡ R2×0.1 in DC, so "accuracy" means DC equivalence, not unique recovery;
  (3) scoring rules logged as D-014 (accepted 2026-11-19).
- [x] Baseline results + write-up in `docs/results/week2/` (README + baseline.csv), 2026-11-19: 60/60 scored,
  44/60 exact label (16 correct only via DC equivalence / hidden-fault `none`), 192 measurements, ~1.5 s.
  qwen3:4b preset given the same 8192 / 600 s as 8b (D-007 extended) before its first runs.
- [x] Owner: guide Part 7 — qwen3:4b (8192 tokens, temp 0) on 3 scenarios, 2026-11-19. **1/3 correct.**
  | Scenario | Result | Steps | Meas. (baseline) | Time |
  |---|---|---|---|---|
  | divider-000 (R1 short) | correct, via equivalent R2 open | 2 | 1 (2) | 128 s |
  | led_driver-002 (RB↔RLED swap) | no_diagnosis: zero tool calls, text answer "RB open", invented a measurement | 2 | 0 (5) | 268 s |
  | opamp_noninv-011 (RG open) | no_diagnosis: zero tool calls; step 2 wrote `{"name": "submit_diagnosis", ...}` as plain text with wrong args, answer "none" (wrong) | 2 | 0 (4) | 409 s |
  Pattern: on non-trivial circuits 4b reasons for 3–6k tokens, then answers like a quiz (`\boxed{none}`) instead of
  calling tools; the one-reminder rule then ends the run. Not a loop bug. Traces in `traces/` (git-ignored).

**Week 2 complete.** All checks in guide Part 8 hold (safety untouched: only the Day 1 commit touches it).

## Next (Week 3) — eval runner, iteration model, scope + current tools
Planned 2026-11-19. Owner chose: 8b default + test 4b no-think; keep the 60 + a 15-scenario dev subset; scope A → B → C.
Plan reviewed by a second Claude session (12 items); owner accepted the recommended set, with item 9 changed (speed =
completion tokens ÷ D-004 tok/s, not raw tokens). Spec `docs/specs/week3.md`, guide `docs/week3-guide.md` (the owner
follows only the guide), dev subset `scenarios/dev-v1.txt`. D-015 and D-016 accepted.
Key finding from the review: Week 2 Part 7 4b failures likely came from context overflow (failing runs used 6.3–6.8k
tokens on step 1 vs a probable 4096 default; the success used 3.6k). Week 3 runs at `OLLAMA_CONTEXT_LENGTH=16384`.
- [x] Owner: guide Part 1, 2026-11-19. Plan merged (PR #11, 640d3e6). Ollama context 16384 confirmed (`ollama ps`;
      `/api/ps` reports `context_length` + `digest`, as the spec assumes). 4b re-check at 16k: **2/3 correct, 3/3 made
      real tool calls** (Week 2: 1/3, 2 with zero tool calls).
      | Scenario | Result | Meas. | Time |
      |---|---|---|---|
      | divider-000 | correct (R2 open ≡ R1 short); token-for-token identical to Week 2 → Ollama is deterministic here | 1 | 126 s |
      | led_driver-002 | wrong: measured `base` only, answered `none` (gave up early) | 1 | 240 s |
      | opamp_noninv-011 | correct (RF short ≡ RG open) | 2 | 371 s |
      Conclusion: the Week 2 "4b not viable" was mostly context overflow. Remaining 4b weakness = stopping after too few
      measurements; 4b is not much faster than 8b because it thinks 5–7k tokens per step (Task B's no-think arms test this).
- [x] Codex Task A: `eval` + `compare` (McNemar), cache (full fingerprint incl. model digest, `--repeat`), server info
      (digest + context warning), `exact_match`, tok/s, one httpx.Client. Merged PR #12 (b60b3cc), 2026-11-19. Reviewed by Claude:
      232 passed, 1 deselected; ruff clean; CI green; no safety/scenario/dep changes; matches spec. Smoke run on the Mac:
      divider-000 (R1 short) → `open R2`, scored correct / not exact, 2 meas., 4035 completion tokens, 22.3 tok/s,
      181 s; digest + context 16384 in the header; second invocation `cached`.
      Review fix in the PR (410685c): cache key now includes `scenario_id`. `rc_filter-001` (RL short) and
      `rc_filter-007` (C1 short) have byte-identical `dut.cir`, so without it -007 reused -001's row (wrong truth,
      wrong `exact`) on full-60 runs. Regression test added.
      Minor, left as-is: `--limit` exits 1 (incomplete selection; literal spec reading); a model missing from
      `/api/tags` gives `digest = None` silently instead of an error; header prints `context_length: [16384]` as a list.
- [~] Codex Task B: `think` flag + 8b no-think preset; owner runs 5 dev arms (incl. 8b repeat = noise floor); fill
      D-015 outcome + results. First attempt (2026-11-19) correctly stopped: neither field disabled thinking on
      `qwen3:4b`. Claude found why: local `qwen3:4b` = Qwen3-4B-Thinking-2507 (thinking-only); on 8b,
      `"reasoning_effort": "none"` works (423 → 4 tokens), `"think": false` is ignored. Owner chose B3 =
      `qwen3:4b-instruct` (pulled; tools ok, no reasoning, 45.1 tok/s, ctx 16384). Spec, guide Part 3 and D-015 amended.
      Code merged PR #13, 2026-12-01. Reviewed by Claude: 237 passed, 1 deselected; ruff clean; CI green; no safety/
      scenario/dep changes. `think` false/true → `reasoning_effort` none/medium; None sends nothing. Note: `think` is a
      new `RunConfig` field, so every cache key changed (only the Task A smoke entry was cached); any future config field
      does the same. **Next: owner runs the 5 arms (guide Part 3), then Claude picks the winner.**
- [ ] Codex Task C: tool sets `dc`/`scope`/`full`, prompt v2, run-time visibility + equivalents, `score_tool_aware`,
      `baseline --tools scope|full`; owner runs C0–C2 on all 60 overnight.
- [ ] Claude: `docs/results/week3/README.md` from the CSVs (paired comparisons).
Deferred to Week 4: see D-015 "Deferred" list.

- Workflow per task: Codex on a branch → `gh pr create` → Claude reviews diff in a new chat → merge.
- Chat hygiene: Day 1 chat closed. Start a fresh "Week 1" chat for PR reviews.

## Open questions
- ~~Laptop specs~~ → MacBook Air, Apple M5, 16 GB (fanless). Models settled in D-004.
- What instruments does the lab have (brand/model, USB/LAN, SCPI?)? **Need the list before the Week 2 spec
  is finalized** (shapes the Instrument ABC); full checks done by end of Week 4 (connect from Mac, `*IDN?`);
  coding against them in Week 5. 2026-11-18: `docs/lab-instruments.md` filled in from owner's links — Keysight
  EDU34450A (or 34450A) DMM, DSOX1202A scope, EDU33211A/12A waveform generator; all SCPI, USB + LAN. Pointer added
  to AGENTS.md + CLAUDE.md. Supply: likely Keysight EDU36311A (CH1 6 V/5 A, CH2+CH3 30 V/1 A, isolated, OVP/OCP);
  one `PowerSupply` object = one channel (D-013, proposed); proposed CH2 main / CH3 second source.
  **Owner to confirm:** exact models from labels; shared or not. Waveform generator: no role yet, decide at
  Week 4/5 planning. Week 5: LED driver and op-amp circuits need two supply channels.
  Role split resolved by D-012 (Task 0). Still open: per-model SCPI drivers + multi-channel supplies (which
  channel feeds the board) — decide in Week 5 once the list is in. Also: on real boards
  `measure_voltage(node)` needs a human (or the Week 7 gantry) to place the probe.
- ~~Does Claude Code work on your seat?~~ → Yes (used for the 2026-11-17 setup).

## Blockers
- None.
