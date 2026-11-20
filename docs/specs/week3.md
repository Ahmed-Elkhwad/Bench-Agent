# Week 3 spec: eval runner, iteration model, scope + current tools

Goal: one command runs the agent over a scenario set, can resume after an interruption, and reports the Week 3 metrics
(D-015). Then two experiments, each changing one variable: which model to iterate with (Task B), and whether giving
the agent a scope and a current meter helps (Task C, D-016).
Read `AGENTS.md` first. All hard rules apply (never touch `safety/` or `tests/safety/`).

Three tasks (A, B, C), each one branch + PR, done in order. Do only the task you're asked to do.
The beginner walkthrough for the owner is `docs/week3-guide.md`.

---

## Key design rules (apply to all tasks)

1. **The frozen suite stays frozen** (D-009). Never edit `scenarios/generated/`. The dev subset lives in
   `scenarios/dev-v1.txt` (one scenario id per line, `#` comments). Anything new computed per scenario (e.g. tool
   visibility in Task C) is computed at run time or cached under `traces/cache/`, never written into
   `scenarios/generated/`.
2. **Truth stays out of the agent's reach.** As in Week 2, `truth.json` is opened only after `run_agent` returns.
   The runner must keep this order, and a test must prove it (same style as the `run --scenario` test).
3. **One variable per experiment.** Each result folder records everything that defines the setup (see the cache key
   and the summary header), so two folders can be diffed to see exactly what changed.
4. **Caching is for resuming, not reproducibility.** Ollama at temperature 0 / seed 0 is close to deterministic but
   not guaranteed. A cache hit means "this exact setup already ran on this scenario", not "it would give the same
   answer again". The noise floor is measured explicitly (`--repeat`, Task B).
5. **Small outputs in git, traces out of git.** Commit `runs.csv` + `summary.md` under `docs/results/week3/<arm>/`.
   Traces stay in `traces/` (git-ignored); the CSV links to them by path.
6. **No new dependencies** this week (stdlib `csv`, `json`, `hashlib`, `math`, `statistics` are enough).
7. **No instrument limits in agent code.** Agent tools validate argument *types* only (strings, finite positive
   numbers). Range limits such as the 10,000-step waveform cap stay in the backend (and from Week 5 in `safety/`);
   their errors go back to the model as tool errors.
8. **Context window = 16384 tokens** (D-015). Ollama's default on a 16 GB Mac is smaller, and the Week 2 Part 7 4b
   failures overflowed 4096 tokens on step 1. The owner sets `OLLAMA_CONTEXT_LENGTH=16384`; the runner records it and
   warns if it's lower (Task A).

---

## Task A: eval runner + metrics (`benchagent eval`, `benchagent compare`)

### CLI
```
benchagent eval --config configs/ollama-qwen3-8b.toml \
    [--scenarios scenarios/generated] [--subset scenarios/dev-v1.txt] \
    [--prompt v1] [--tools dc] [--repeat 0] [--limit N] [--rerun] \
    --out docs/results/week3/<arm-name>

benchagent compare docs/results/week3/<arm-a> docs/results/week3/<arm-b> [--metric exact]
```
- `--subset`: run only the listed ids, in file order. Unknown ids are an error before any run starts.
- `--tools`: only `dc` exists in Task A (the current 3 tools). Task C adds `scope` and `full`. Keep it as a parameter
  now so Task C doesn't change the CLI shape.
- `--repeat K` (default 0): repeat index, part of the cache key. `--repeat 1` reruns the same setup as an independent
  sample (noise floor) without touching the `--repeat 0` cache entries.
- `--limit N`: stop after N *new* (uncached) runs. Useful for a 1-scenario smoke test.
- `--rerun`: ignore the cache for this invocation (but still write fresh entries).
- Prints one line per scenario as it finishes (`[3/15] led_driver-002 correct 4 meas 212 s`, or `cached`), then the
  summary.
- Exit code 0 if every scenario has a row (any status), non-zero on a setup error.
- `compare`: reads two `runs.csv`, pairs rows by `scenario_id` (only ids present in both), and prints: counts for
  both-right / A-only / B-only / both-wrong on the chosen metric (`correct`, `exact`, or Task C's
  `correct_tool_aware`), the ids that B fixed and broke, and an exact McNemar p-value (two-sided binomial test on the
  discordant pairs, pure `math.comb`). Also mean measurements and mean completion tokens for both on the paired ids.

### Code layout
- `src/benchagent/eval/scenarios.py`: `load_scenario_ids(scenarios_dir, subset_path=None) -> list[str]`,
  `scenario_circuit(scenario_id) -> str` (move `_scenario_circuit` out of `cli.py`; `cli.run` and `cli.baseline` use
  it too).
- `src/benchagent/eval/runner.py`: `run_eval(config, scenarios_dir, ids, prompt_version, tool_set, out_dir,
  cache_dir, backend_factory, repeat=0, rerun=False, limit=None, server_info_fn=...) -> list[Row]`.
  `backend_factory` and `server_info_fn` are injectable so tests use fakes (no Ollama in CI).
- `src/benchagent/eval/server_info.py`: `ollama_info(config) -> dict` (see below).
- `src/benchagent/eval/report.py`: pure functions `rows_to_csv`, `read_rows`, `summarize(rows) -> dict`,
  `summary_markdown(summary, meta) -> str`, `wilson(k, n)`, `mcnemar_exact(b, c)`, `compare(rows_a, rows_b, metric)`.
- `cli.py` stays thin.

### Server info (context window + model digest)
- Root URL = `config.base_url` with a trailing `/v1` removed.
- **Before** any run: `GET {root}/api/tags`, find `config.model`, take its `digest`. If the server answers but has no
  `/api/tags` (404, i.e. not Ollama) → `digest = None`. If the connection fails → stop with "Cannot reach the model
  server at <url>. Is Ollama running?" (don't start a run that would only produce `llm_error`s).
- **After** the first uncached run: `GET {root}/api/ps`, take `context_length` for the model if present (else `None`).
  If it's a number below 16384, print a loud warning (`WARNING: Ollama context is 4096 tokens; set
  OLLAMA_CONTEXT_LENGTH=16384, see docs/week3-guide.md Part 1`) and record it. Don't abort.
- Both values go into each `Row` (`model_digest`, `context_length`) and the summary header.

### Cache
- Key = sha256 of a canonical JSON (sorted keys) of:
  - `dut.cir` sha256, and sha256 of the circuit's reference `.cir` + `.toml`
  - `asdict(config)`, `model_digest` (may be `null`)
  - prompt version + prompt file sha256
  - tool set name + sha256 of that set's tool schemas (canonical JSON)
  - loop constants: `REMINDER` text and the "two text replies in a row ends the run" limit (make it a named constant
    in `loop.py`)
  - `repeat`, and `CACHE_VERSION = 1` (a constant in `runner.py`; bump it if `Row` changes meaning)
- `context_length` is recorded, not keyed (it's only known after a run starts).
- Store under `traces/cache/<key>.json` = the finished `Row` as JSON. Write atomically (write `<key>.json.tmp`, then
  `os.replace`), so Ctrl-C never leaves a half-written entry.
- Runs ending in `llm_error` are **not** cached (they should be retried next time). All other statuses are cached.
- `--rerun` skips the lookup but still writes.

### `Row` (dataclass, one per scenario) → `runs.csv` columns in this order
`scenario_id, circuit, true_type, true_component, dc_visible, status, predicted_type, predicted_component, correct,
exact, measurements, baseline_measurements, real_tool_calls, text_tool_calls, steps, prompt_tokens,
completion_tokens, llm_s, tok_per_s, wall_s, repeat, model_digest, context_length, cached, trace_path`
- `correct` = `scoring.score` (D-014, unchanged).
- `exact` = new `scoring.exact_match(diagnosis, truth)`: fault type equal, and refs equal to the *injected* fault's
  refs (for `swapped`: predicted refs ⊆ {component, with}, non-empty, same rule as `_matches`). Healthy truth: exact iff
  `none`. `indistinguishable_from` is **ignored** here, and so is the hidden-fault `none` rule. Reuse `_refs`/`_matches`.
- `baseline_measurements` = number of the circuit's probe nodes (what the DC baseline always uses).
- `real_tool_calls` = count of parsed tool calls across the trace.
- `text_tool_calls` = number of steps whose `content` (thinking already stripped) contains a tool call written as
  text, i.e. matches `"name"\s*:\s*"(get_netlist|measure_voltage|submit_diagnosis|measure_current|capture_waveform)"`.
  This is the Week 2 Part 7 failure mode; it's a diagnostic only and doesn't change behaviour.
- `llm_s` = sum of step `latency_s`; `tok_per_s` = `completion_tokens / llm_s` (empty if `llm_s` is 0). This shows
  thermal throttling: on a fanless Mac, a hot laptop lowers tok/s, which wall time alone hides.
- `cached` = whether this row came from the cache in this invocation.

### `summary.md` (+ the same numbers printed)
Header: date, git sha (`git rev-parse --short HEAD`, or `unknown`), config (all fields), model digest, context length,
prompt version + sha256, tool set, repeat, scenario set (dir + subset file + count).
Then a table, with rows Overall / DC-visible / Non-DC-visible / each circuit / each true fault type, and columns:
- `n`
- **scored acc.** (`correct`), **exact acc.** (`exact`)
- **tool-call rate** = fraction of runs with `real_tool_calls ≥ 1`
- **diagnosed rate** = fraction with status `diagnosed`
- **mean meas.** and **mean baseline meas.**
- **meas. ratio** = Σ measurements / Σ baseline_measurements, over *correct* runs only (the D-010 comparison: does
  the agent reach the right answer with fewer measurements?)
- **mean completion tokens**, **mean tok/s**, **mean wall s**

Below the table: status counts (`diagnosed`, `no_diagnosis`, `max_steps`, `llm_error`), a Wilson 95% interval for
overall scored and exact accuracy, and the context-length warning again if it applied.

### Small fixes bundled in Task A
- `OpenAICompatBackend`: reuse one `httpx.Client` per backend instance (lazily created; add `close()`; the runner
  closes it at the end). Week 1 review note. `transport` injection for tests must keep working.
- `run_agent` gets a `tool_set: str = "dc"` argument; it's recorded on the `Trace` (new field `tool_set`). Only `"dc"`
  is valid in Task A.

### Tests (`tests/eval/test_runner.py`, `test_report.py`, `test_server_info.py`, plus scoring tests)
- A fake backend that submits a fixed diagnosis: two runs over 2 scenarios → second invocation is all `cached`, and
  the backend is not called.
- A change to any cache-key input (config field, prompt version, tool set, repeat, digest, `REMINDER`) misses the
  cache. `--repeat 1` doesn't reuse `--repeat 0` entries.
- `llm_error` is not cached. `--limit 1` runs exactly one new scenario.
- Unknown subset id → error before any backend call. Unreachable server → clear error before any run.
- `ollama_info` with an `httpx.MockTransport`: digest found; 404 → `None`; `context_length` 4096 → warning printed.
- Truth order: monkeypatch file opening (same approach as the Week 2 `run --scenario` test) to prove `truth.json` is
  read only after `run_agent` returns.
- `exact_match`: healthy/none, an equivalent-only answer (divider-006 `R1 short`) is correct but not exact,
  swapped with either ref, hidden-fault `none` is correct but not exact.
- `text_tool_calls` counts the Part 7 example (`{"name": "submit_diagnosis", ...}` in content).
- Summary on a hand-built list of rows: rates, meas. ratio over correct runs only, Wilson interval for 0/n and n/n.
- `mcnemar_exact`: (0, 0) → 1.0; (6, 1) → 0.125; symmetric in its arguments. `compare` on two hand-built CSVs lists the
  right fixed/broke ids.

### Done when
`uv run benchagent eval --config configs/ollama-qwen3-8b.toml --subset scenarios/dev-v1.txt --limit 1 --out /tmp/x`
works on the Mac, a second identical invocation prints `cached` for that row, the summary header shows the digest and
context length, and pytest + ruff pass. PR description: the summary for the 1-scenario smoke run.

---

## Task B: iteration-model experiment (config flag + dev-subset runs)

Question: can a faster setup replace qwen3:8b with thinking for day-to-day iteration without losing tool use? (D-015)

### Code (small)
- `RunConfig.think: bool | None = None`. `None` = send nothing (current behaviour). `False` → payload gets
  `"reasoning_effort": "none"`; `True` → `"reasoning_effort": "medium"`.
- **Already checked (2026-11-19, Ollama 0.40.16, first Codex attempt + Claude).** On `/v1/chat/completions`, a
  top-level `"think": false` is ignored. `"reasoning_effort": "none"` works on `qwen3:8b` (423 → 4 completion tokens
  on "What is 17 times 23?", no `reasoning` field); `low`/`medium`/`high` all behave like the default (thinking on).
  Local `qwen3:4b` is Qwen3-4B-**Thinking**-2507 (same weights as the `qwen3:4b-thinking` tag, 262k context, template
  always opens `<think>`), so nothing turns its thinking off. Before coding, re-run one curl against `qwen3:8b` with
  `"reasoning_effort": "none"` to confirm, and put the command and result in the PR description. Don't use a
  `/no_think` prompt suffix (a prompt change = a different variable).
- New config: `configs/ollama-qwen3-8b-nothink.toml` (copy the 8b preset + `think = false`). B3 needs no code: it uses
  `configs/ollama-qwen3-4b-instruct.toml` (already on main) = the 4b preset with `model = "qwen3:4b-instruct"` (Qwen3-4B-Instruct-2507,
  the non-thinking sibling of the same base; no `think` key). Keep `max_tokens = 8192`, `timeout_s = 600` in both so
  the budget stays the same.
- Tests: payload contains `reasoning_effort` only when `think` is not `None`, with the right value for each; unknown-key
  rejection still works.

### Runs (the owner runs these on the Mac; dev subset, prompt v1, tools dc, context 16384)
| Arm | Config | Repeat | Out |
|---|---|---|---|
| B1 | `ollama-qwen3-8b.toml` | 0 | `docs/results/week3/dev-8b-think` |
| B1-r1 | `ollama-qwen3-8b.toml` | 1 | `docs/results/week3/dev-8b-think-r1` |
| B2 | `ollama-qwen3-4b.toml` | 0 | `docs/results/week3/dev-4b-think` |
| B3 | `ollama-qwen3-4b-instruct.toml` | 0 | `docs/results/week3/dev-4b-instruct` |
| B4 | `ollama-qwen3-8b-nothink.toml` | 0 | `docs/results/week3/dev-8b-nothink` |

B1 vs B1-r1 = noise floor (how many scenarios flip with no change at all). B1 vs B4 isolates thinking; B2 vs B3 is
thinking vs instruct fine-tune of the same 4b base (two models, not one switch, so it doesn't isolate thinking alone);
B1 vs B2 isolates model size.

### Decision rule (write the outcome into D-015)
An arm qualifies if tool-call rate ≥ 14/15 **and** exact acc. is no more than 2 scenarios below B1. (Exact, not
scored: 7 of the 15 dev scenarios accept `none` under D-014, so scored acc. rewards a model that gives up.)
Among qualifying arms, pick the fastest by **estimated time** = mean completion tokens ÷ that model's tok/s from D-004
(8b 23.1, 4b 44.4; use 44.4 for 4b-instruct too, measured 45.1). Raw wall time is reported but not used, because later arms run on a hotter laptop. If no arm
qualifies, 8b-think stays. If B1 vs B1-r1 flips more than 2 scenarios, the "2 below B1" margin is inside the noise:
say so in D-015 and prefer B1. With n = 15 this only decides what to iterate with; Task C's claims use all 60 on
8b-think regardless.

---

## Task C: scope + current tools (D-016)

Question: does giving the agent a scope (`capture_waveform`) and a current meter (`measure_current`) let it find
faults that DC voltages can't show, and at what measurement cost? A scope is realistic on a real board (probe it like
a DMM); an in-line current measurement usually means cutting the circuit, so the two are tested separately. A
tool-matched fault-dictionary baseline is added too (D-010: a weak baseline would flatter the agent).

### Prompt v2 (needed so all arms use the same prompt)
`system_v1.txt` says "by measuring node voltages", which would steer the new arms away from their new tools. Add
`src/benchagent/agent/prompts/system_v2.txt`: identical to v1 except that the sentence becomes "Find it by taking
measurements with the tools and comparing them with what the reference design should produce." Don't change
`system_v1.txt`. All Task C arms use v2, so v2 + dc is the control.

### Tool sets
| Set | Tools |
|---|---|
| `dc` | `get_netlist`, `measure_voltage`, `submit_diagnosis` (unchanged) |
| `scope` | `dc` + `capture_waveform` |
| `full` | `scope` + `measure_current` |

- `capture_waveform(node, t_stop, t_step)` (arguments in seconds, numbers not strings): "Record a node's voltage after
  the supply switches on at t = 0 (1 µs rise). Returns 21 evenly spaced samples from 0 to t_stop." The tool resamples
  the backend's adaptive points by linear interpolation to 21 points `[[t, v], ...]` (4 significant figures each)
  plus `"final_volts"`, so a long capture can't flood the context. Counts as 1 measurement. Backend `ValueError`s
  (too many steps, non-positive times) go back to the model as tool errors (rule 7: no limits in the agent layer).
- `measure_current(element)`: "Measure the DC current through a component in amperes. Two-terminal parts: positive
  flows from the first-listed node to the second. Transistors: collector current, positive into the collector.
  Voltage sources: positive means the source is delivering current." Counts as 1 measurement.
  Errors (`UnknownElementError`) return `{"error", "valid_elements"}` like `valid_nodes` today.
- **Tool set vs bench:** `run_agent` raises `ValueError` before the first LLM call if the tool set needs a role the
  bench lacks (`scope`/`full` need `bench.scope`). Week 5 benches without a scope must fail loudly, not offer a dead
  tool.
- `AgentTools` argument validation: string arguments stay strings; the two waveform times must be finite positive
  numbers (reject bools and strings).
- Element exposure: the bench is built with `probe_elements` = the **reference** netlist's top-level components minus
  `X*` instances (STATUS Week 2 note: `X1` is listed but always raises). The sim already hides `ROPEN_*`/`RSHORT_*`.
  This applies to `run`, `eval` and the baselines. Valid-element lists in errors must never include helpers.
- `Row` gains `n_voltage, n_waveform, n_current` (counts by kind; `measurements` stays the sum). Bump `CACHE_VERSION`.

### Tool-aware visibility + equivalents (`src/benchagent/eval/visibility.py`)
`observe(netlist, circuit, tool_set) -> dict`, a deterministic signature:
- `dc`: probe voltages (same as `simulate_probes`).
- `scope`: + a waveform at every probe node with a **fixed window** `t_stop = 10 ms, t_step = 10 µs` (constants in the
  module), resampled to the same 21 points as the tool.
- `full`: `scope` + the current of every exposed element.

`signatures_match(a, b)`: voltages (including waveform samples) use the existing `probes_match` rule (10 mV or 1%);
currents use 1 µA or 1%. Keep the generator's direction: the second argument is the one that scales the 1%
(`probes_match(dut, candidate)`), so the `dc` results reproduce the stored lists exactly.
- `visible(truth, dut_netlist, tool_set) -> bool`: DUT signature doesn't match the reference's.
- `equivalents(truth, dut_netlist, tool_set) -> list[dict]`: catalog faults (`faults.catalog`) whose signature matches
  the DUT's under that tool set, computed **at run time**, never written into the scenario folders.
- Cache both per (scenario, tool set) under `traces/cache/visibility/`.
- For `dc`, `visible` must equal the stored `dc_visible`, and `equivalents` must equal the stored
  `indistinguishable_from`, on all 60 (tests, marked `ngspice`).

Notes: the fixed window is the *dictionary's* view; the agent picks its own `t_stop`. Some faults may stay hidden even
with a scope (e.g. regulator C1: the emitter follower charges C1 fast at power-on). Report what the computation says;
don't tune the window to make faults appear.

### Scoring (D-016)
- New `scoring.score_tool_aware(diagnosis, truth, tool_set, visible, equivalents)`: like `score`, but it uses the
  tool set's `equivalents` instead of `indistinguishable_from`, and accepts `none` on a faulty board only if the fault is
  not `visible` with that tool set. Healthy boards: `none` only (D-014). For `dc` it equals `score` on all 60 (test).
- Report **all three**: scored (D-014, comparable with Week 2), tool-aware, and exact.
- `Row` gains `correct_tool_aware`, `visible_with_tools`, `baseline_meas_tools` (the tool-matched baseline's count:
  `dc` = probe nodes; `scope` = 2 × probe nodes; `full` = 2 × probe nodes + exposed elements).
- Summary adds a **tool-aware acc.** column, a "Hidden under DC" group (the 12 non-DC-visible scenarios), and two
  measurement ratios: vs the DC baseline (`baseline_measurements`) and vs the tool-matched baseline
  (`baseline_meas_tools`).

### Tool-matched baselines
`benchagent baseline --tools {dc,scope,full}` builds the fault dictionary from `observe(..., tool_set)` and matches with
the same normalized squared distance (currents normalized by `max(|I|, 1 µA)`). Its `measurements` =
`baseline_meas_tools`. `--tools dc` (the default) must reproduce Week 2's `baseline.csv` exactly apart from `wall_s`.
Its CSV gets `exact` and `correct_tool_aware` as **new columns after `wall_s`**, so the first 9 columns stay
comparable with Week 2 by `cut -d, -f1-9`. Outputs: `docs/results/week3/baseline-scope/`,
`docs/results/week3/baseline-full/`.

### Runs (owner, overnight; all 60 scenarios, qwen3:8b think, prompt v2, context 16384)
| Arm | Tools | Out |
|---|---|---|
| C0 | dc | `docs/results/week3/full60-8b-v2-dc` |
| C1 | scope | `docs/results/week3/full60-8b-v2-scope` |
| C2 | full | `docs/results/week3/full60-8b-v2-full` |

Compare with `benchagent compare` (paired): C0 vs C1, C1 vs C2, on exact and tool-aware accuracy; plus the
hidden-under-DC group, measurements by kind, both measurement ratios, and wall time. Check differences against the
B1 vs B1-r1 noise floor. Only claim what holds in the paired count and the McNemar p-value.

### Tests
- Tool schemas: `dc` = 3 tools, `scope` = 4, `full` = 5; trace records the tool set.
- `run_agent` with `scope`/`full` on a bench without a scope → `ValueError` before any LLM call.
- `capture_waveform` resampling: 21 points, endpoints at 0 and t_stop, interpolation correct on a hand-made series.
- Numeric-argument validation (string, bool, negative, inf rejected).
- `measure_current("X1")` → unknown-element error listing no `X*`, `ROPEN_*` or `RSHORT_*`.
- `ngspice` mark: `visible(…, "dc") == dc_visible` and `equivalents(…, "dc") == indistinguishable_from` for all 60;
  `score_tool_aware(…, "dc") == score` for all 60; `baseline --tools dc` equals the committed Week 2 CSV, ignoring
  `wall_s` and the new columns.

### Done when
PR merged with the visibility table (per scenario: `dc_visible`, `visible(scope)`, `visible(full)`) and both new
baseline summaries in the PR description. Then C0–C2 results + `docs/results/week3/README.md` (Claude writes it from
the CSVs).

---

## Not this week (logged in D-015)
A second reminder or other loop/prompt tweaks for 4b, the `/no_think` prompt suffix, hosted models, growing the suite
(new generator_version), supply-current readback as its own tool, and real-hardware waveform capture (D-016 note).
