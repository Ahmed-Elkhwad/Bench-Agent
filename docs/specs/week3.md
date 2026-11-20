# Week 3 spec: eval runner, iteration model, current + waveform tools

Goal: one command runs the agent over a scenario set, can resume after an interruption, and reports the Week 3 metrics
(D-015). Then two experiments, each changing one variable: which model to iterate with (Task B), and whether giving
the agent current and waveform tools helps (Task C, D-016).
Read `AGENTS.md` first. All hard rules apply (never touch `safety/` or `tests/safety/`).

Three tasks (A, B, C), each one branch + PR, done in order. Do only the task you're asked to do.
The beginner walkthrough for the owner is `docs/week3-guide.md`.

---

## Key design rules (apply to all tasks)

1. **The frozen suite stays frozen** (D-009). Never edit `scenarios/generated/`. The dev subset lives in
   `scenarios/dev-v1.txt` (one scenario id per line, `#` comments). Anything new computed per scenario (e.g. tool
   visibility in Task C) is computed at run time or written under `docs/results/`, never into `scenarios/generated/`.
2. **Truth stays out of the agent's reach.** As in Week 2, `truth.json` is opened only after `run_agent` returns.
   The runner must keep this order, and a test must prove it (same style as the `run --scenario` test).
3. **One variable per experiment.** Each result folder records its full config, prompt version, prompt sha256 and
   tool set, so two folders can be diffed to see exactly what changed.
4. **Caching is for resuming, not reproducibility.** Ollama at temperature 0 / seed 0 is close to deterministic but
   not guaranteed. A cache hit means "this exact setup already ran on this scenario", not "it would give the same
   answer again".
5. **Small outputs in git, traces out of git.** Commit `runs.csv` + `summary.md` under `docs/results/week3/<arm>/`.
   Traces stay in `traces/` (git-ignored); the CSV links to them by path.
6. **No new dependencies** this week (stdlib `csv`, `json`, `hashlib`, `statistics` are enough).

---

## Task A: eval runner + metrics (`benchagent eval`)

### CLI
```
benchagent eval --config configs/ollama-qwen3-8b.toml \
    [--scenarios scenarios/generated] [--subset scenarios/dev-v1.txt] \
    [--prompt v1] [--tools dc] [--limit N] [--rerun] \
    --out docs/results/week3/<arm-name>
```
- `--subset`: run only the listed ids, in file order. Unknown ids are an error before any run starts.
- `--tools`: only `dc` exists in Task A (the current 3 tools). Task C adds `full`. Keep it as a parameter now so
  Task C doesn't change the CLI shape.
- `--limit N`: stop after N *new* (uncached) runs. Useful for a 1-scenario smoke test.
- `--rerun`: ignore the cache for this invocation (but still write fresh entries).
- Prints one line per scenario as it finishes (`[3/15] led_driver-002 correct 4 meas 212 s`), then the summary.
- Exit code 0 if every scenario has a row (any status), non-zero on a setup error.

### Code layout
- `src/benchagent/eval/scenarios.py`: `load_scenario_ids(scenarios_dir, subset_path=None) -> list[str]`,
  `scenario_circuit(scenario_id) -> str` (move `_scenario_circuit` out of `cli.py`; `cli.run` and `cli.baseline` use
  it too).
- `src/benchagent/eval/runner.py`: `run_eval(config, scenarios_dir, ids, prompt_version, tool_set, out_dir,
  cache_dir, backend_factory, rerun=False, limit=None) -> list[Row]`. `backend_factory` is injectable so tests use a
  fake LLM backend (no Ollama in CI).
- `src/benchagent/eval/report.py`: pure functions `rows_to_csv(rows, path)`, `summarize(rows) -> dict`,
  `summary_markdown(summary, meta) -> str`.
- `cli.py` stays thin.

### Cache
- Key = sha256 of a canonical JSON (sorted keys) of: `dut.cir` sha256, `asdict(config)`, prompt version, prompt file
  sha256, tool set, and `CACHE_VERSION = 1` (a constant in `runner.py`; bump it if `Row` changes meaning).
- Store under `traces/cache/<key>.json` = the finished `Row` as JSON. Write atomically (write `<key>.json.tmp`, then
  `os.replace`), so Ctrl-C never leaves a half-written entry.
- Runs ending in `llm_error` are **not** cached (they should be retried next time). All other statuses are cached.
- `--rerun` skips the lookup but still writes.

### `Row` (dataclass, one per scenario) → `runs.csv` columns in this order
`scenario_id, circuit, true_type, true_component, dc_visible, status, predicted_type, predicted_component, correct,
exact, measurements, baseline_measurements, real_tool_calls, text_tool_calls, steps, prompt_tokens,
completion_tokens, wall_s, cached, trace_path`
- `correct` = `scoring.score` (D-014, unchanged).
- `exact` = new `scoring.exact_match(diagnosis, truth)`: fault type equal, and refs equal to the *injected* fault's
  refs (for `swapped`: predicted refs ⊆ {component, with}, non-empty, same rule as `_matches`). Healthy truth: exact iff
  `none`. `indistinguishable_from` is **ignored** here, and so is the hidden-fault `none` rule. Reuse `_refs`/`_matches`.
- `baseline_measurements` = number of the circuit's probe nodes (what the DC baseline always uses).
- `real_tool_calls` = count of parsed tool calls across the trace.
- `text_tool_calls` = number of steps whose `content` (thinking already stripped) contains a tool call written as
  text, i.e. matches `"name"\s*:\s*"(get_netlist|measure_voltage|submit_diagnosis|measure_current|capture_waveform)"`.
  This is the Week 2 Part 7 failure mode; it's a diagnostic only and doesn't change behaviour.
- `cached` = whether this row came from the cache in this invocation.

### `summary.md` (+ the same numbers printed)
Header: date, git sha (`git rev-parse --short HEAD`, or `unknown`), config (all fields), prompt version + sha256,
tool set, scenario set (dir + subset file + count).
Then a table, with rows Overall / DC-visible / Non-DC-visible / each circuit / each true fault type, and columns:
- `n`
- **scored acc.** (`correct`), **exact acc.** (`exact`)
- **tool-call rate** = fraction of runs with `real_tool_calls ≥ 1`
- **diagnosed rate** = fraction with status `diagnosed`
- **mean meas.** and **mean baseline meas.**
- **meas. ratio** = Σ measurements / Σ baseline_measurements, over *correct* runs only (the D-010 comparison: does
  the agent reach the right answer with fewer measurements?)
- **mean wall s**, **mean completion tokens**

Below the table: status counts (`diagnosed`, `no_diagnosis`, `max_steps`, `llm_error`), and a Wilson 95% interval for
overall scored accuracy (a 5-line pure function; no scipy).

### Small fixes bundled in Task A
- `OpenAICompatBackend`: reuse one `httpx.Client` per backend instance (lazily created; add `close()`; the runner
  closes it at the end). Week 1 review note. `transport` injection for tests must keep working.
- `run_agent` gets a `tool_set: str = "dc"` argument; it's recorded on the `Trace` (new field `tool_set`). Only `"dc"`
  is valid in Task A.

### Tests (`tests/eval/test_runner.py`, `test_report.py`, plus scoring tests)
- A fake backend that submits a fixed diagnosis: two runs over 2 scenarios → second invocation is all `cached`, and
  the backend is not called.
- A change to any cache-key input (config field, prompt version, tool set) misses the cache.
- `llm_error` is not cached. `--limit 1` runs exactly one new scenario.
- Unknown subset id → error before any backend call.
- Truth order: monkeypatch file opening (same approach as the Week 2 `run --scenario` test) to prove `truth.json` is
  read only after `run_agent` returns.
- `exact_match`: healthy/none, an equivalent-only answer (divider-006 `R1 short`) is correct but not exact,
  swapped with either ref, hidden-fault `none` is correct but not exact.
- `text_tool_calls` counts the Part 7 example (`{"name": "submit_diagnosis", ...}` in content).
- Summary on a hand-built list of rows: rates, meas. ratio over correct runs only, Wilson interval for 0/n, n/n.

### Done when
`uv run benchagent eval --config configs/ollama-qwen3-8b.toml --subset scenarios/dev-v1.txt --limit 1 --out /tmp/x`
works on the Mac, a second identical invocation prints `cached` for that row, and pytest + ruff pass.
PR description: the summary for the 1-scenario smoke run.

---

## Task B: iteration-model experiment (config flag + dev-subset runs)

Question: can a faster setup replace qwen3:8b for day-to-day iteration without losing tool use? (D-015)

### Code (small)
- `RunConfig.think: bool | None = None`. `None` = send nothing (current behaviour). `False`/`True` = ask the server to
  turn thinking off/on.
- **Check before coding** how Ollama's OpenAI-compatible `/v1/chat/completions` endpoint accepts this. Try with `curl`
  against `qwen3:4b`: (a) top-level `"think": false`, (b) `"reasoning_effort": "none"`. Use the first one that
  measurably works (no `reasoning` in the reply and far fewer completion tokens on the same prompt). Write the
  curl commands and their results in the PR description. If neither works, stop and report. Don't fall back to a
  `/no_think` prompt suffix; that would be a prompt change (a different variable).
- New configs: `configs/ollama-qwen3-4b-nothink.toml`, `configs/ollama-qwen3-8b-nothink.toml` (copy the existing
  preset + `think = false`). Keep `max_tokens = 8192`, `timeout_s = 600` so the budget stays the same.
- Tests: payload contains the chosen field only when `think` is not `None`; unknown-key rejection still works.

### Runs (the owner runs these on the Mac; dev subset, prompt v1, tools dc)
| Arm | Config | Out |
|---|---|---|
| B1 | `ollama-qwen3-8b.toml` | `docs/results/week3/dev-8b-think` |
| B2 | `ollama-qwen3-4b.toml` | `docs/results/week3/dev-4b-think` |
| B3 | `ollama-qwen3-4b-nothink.toml` | `docs/results/week3/dev-4b-nothink` |
| B4 | `ollama-qwen3-8b-nothink.toml` | `docs/results/week3/dev-8b-nothink` |

B2 vs B3 isolates thinking on the 4b model, and B1 vs B2 isolates model size.

### Decision rule (write the outcome into D-015)
Pick the **fastest** arm (by mean wall s) that has tool-call rate ≥ 14/15 **and** scored accuracy no more than 2
scenarios below B1. If none qualifies, 8b-think stays the iteration model. With n = 15, this is a coarse filter, not a
result; it only decides what to iterate with. Task C's claims use the full 60 scenarios on 8b-think regardless.

---

## Task C: current + waveform tools (D-016)

Question: does giving the agent `measure_current` and `capture_waveform` let it find faults that DC voltages can't
show, and at what measurement cost? It also checks whether the full-tool dictionary baseline finds them too
(D-010: a weak baseline would flatter the agent).

### Prompt v2 (needed so both arms use the same prompt)
`system_v1.txt` says "by measuring node voltages", which would steer the full-tools arm away from its new tools. Add
`src/benchagent/agent/prompts/system_v2.txt`: identical to v1 except that the sentence becomes "Find it by taking
measurements with the tools and comparing them with what the reference design should produce." Don't change
`system_v1.txt`. Both Task C arms use v2, so prompt v2 + dc is the control and prompt v2 + full is the treatment.

### Tool set `full` = `dc` + two tools
- `measure_current(element)`: "Measure the DC current through a component in amperes. Two-terminal parts: positive
  flows from the first-listed node to the second. Transistors: collector current, positive into the collector.
  Voltage sources: positive means the source is delivering current." Counts as 1 measurement.
  Errors (`UnknownElementError`) return `{"error", "valid_elements"}` like `valid_nodes` today.
- `capture_waveform(node, t_stop, t_step)` (arguments in seconds, numbers not strings): "Record a node's voltage after
  the supply switches on at t = 0 (1 µs rise). Returns 21 evenly spaced samples from 0 to t_stop." The tool resamples
  the backend's adaptive points by linear interpolation to 21 points `[[t, v], ...]` (4 significant figures each)
  plus `"final_volts"`, so a long capture can't flood the context. Counts as 1 measurement. Backend `ValueError`s
  (too many steps, non-positive times) go back to the model as tool errors.
- `AgentTools` argument validation: `get_netlist`/`measure_*`/`submit_diagnosis` still require strings; the two
  waveform times must be finite positive numbers (reject bools).
- Element exposure: the bench is built with `probe_elements` = the **reference** netlist's top-level components minus
  `X*` instances (STATUS Week 2 note: `X1` is listed but always raises). The sim already hides `ROPEN_*`/`RSHORT_*`.
  This applies to `run`, `eval` and the full baseline. Valid-element lists in errors must never include helpers.
- `Row` gains `n_voltage, n_current, n_waveform` (measurement counts by kind; `measurements` stays the sum). Bump
  `CACHE_VERSION`.

### Tool-aware visibility (`src/benchagent/eval/visibility.py`)
`observe(netlist, circuit, tool_set) -> dict` returns a deterministic signature:
- `dc`: probe voltages (same as `simulate_probes`).
- `full`: + current of every exposed element + a waveform at every probe node with a **fixed window**
  `t_stop = 10 ms, t_step = 10 µs` (constants in the module), resampled to the same 21 points as the tool.

`visible(truth, tool_set) -> bool`: compare the DUT's signature against the reference's signature. Voltages
(including waveform samples) use the existing `probes_match` rule (10 mV or 1%). Currents use 1 µA or 1%. Cache per
scenario under `traces/cache/visibility/`. The Week 2 `dc_visible` flag must match `visible(truth, "dc")` on all 60
(add that as a test, marked `ngspice`).

Notes: this window is the *dictionary's* view; the agent picks its own `t_stop`. Some faults may stay hidden even with
full tools (e.g. regulator C1, because the emitter follower charges C1 fast at power-on). Report what the computation
says; don't tune the window to make faults visible.

### Scoring (D-016)
- New `scoring.score_tool_aware(diagnosis, truth, tool_set, visible_fn)`: same as `score`, except that `none` on a
  faulty board is correct only if the fault is **not** visible to that tool set. For `dc` it equals `score` exactly
  (test this on all 60).
- `indistinguishable_from` stays the DC list in both arms. That's lenient to the full arm (e.g. divider R1 short vs
  R2 open differ in current), so **exact acc.** is the metric that shows better identification.
- `Row` gains `correct_tool_aware` and `visible_with_tools`. Summary adds a **tool-aware acc.** column and a
  "Hidden under DC" group (the 12 non-DC-visible scenarios).

### Full-tool baseline
`benchagent baseline --tools full` builds the fault dictionary from `observe(..., "full")` and matches with the same
normalized squared distance (currents normalized by `max(|I|, 1 µA)`). Its `measurements` = probe nodes + exposed
elements + probe nodes (one waveform each). `--tools dc` (the default) must reproduce Week 2's `baseline.csv` exactly
(apart from `wall_s`). Write the output to `docs/results/week3/baseline-full/`.

### Runs (owner, overnight; full 60 scenarios, qwen3:8b think, prompt v2)
| Arm | Tools | Out |
|---|---|---|
| C0 | dc | `docs/results/week3/full60-8b-v2-dc` |
| C1 | full | `docs/results/week3/full60-8b-v2-full` |

Compare C0 vs C1 per scenario (paired): scored, tool-aware and exact accuracy; hidden-under-DC group; measurements by
kind; wall time. Also compare against the DC baseline and the full baseline. With 60 scenarios, only claim differences
that hold up in a paired count (e.g. "C1 fixed 6 scenarios, broke 1").

### Tests
- Tool schemas: `full` exposes 5 tools, `dc` exposes 3; trace records the tool set.
- `capture_waveform` resampling: 21 points, endpoints at 0 and t_stop, interpolation correct on a hand-made series.
- Numeric-argument validation (string, bool, negative, inf rejected).
- `measure_current("X1")` → unknown-element error listing no `X*`, `ROPEN_*` or `RSHORT_*`.
- `visible(truth, "dc") == truth["dc_visible"]` for all 60 (`ngspice` mark). `score_tool_aware(..., "dc") == score`
  for all 60.
- `baseline --tools dc` output equals the committed Week 2 CSV, ignoring `wall_s` (`ngspice` mark).

### Done when
PR merged with the visibility table (per scenario: `dc_visible`, `visible(full)`) in the PR description, then C0 and C1
results + `docs/results/week3/README.md` written (Claude does the write-up from the CSVs).
