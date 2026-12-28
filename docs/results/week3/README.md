# Week 3 results: eval harness, iteration model, tool sets

Three deliverables this week (specs `docs/specs/week3.md`, decisions D-015/D-016):
1. A resumable `benchagent eval`/`compare` harness with caching, Wilson intervals, and McNemar pairing (Task A).
2. A fast iteration model chosen on the 15-scenario dev subset (Task B) — see D-015's outcome.
3. `scope`/`full` tool sets tested on the frozen 60-scenario suite (Task C, this README).

All full-60 runs: `qwen3:8b` with thinking on, prompt v2, context 16384, git sha `e992643`. `dc` is the control
(same model/prompt as Week 2, new prompt wording only).

## Headline numbers

| Arm | scored acc. | tool-aware acc. | exact acc. | diagnosed | no_diagnosis | llm_error | mean meas. | meas. ratio (vs DC base) | mean wall s |
|---|---|---|---|---|---|---|---|---|---|
| C0 `dc` | 66.7% | 66.7% | 41.7% | 59 | 1 | 0 | 2.18 | 0.70 | 811 |
| C1 `scope` | 48.3% | 35.0% | 26.7% | 55 | 4 | 1 | 2.40 | 0.83 | 811 |
| C2 `full` | 55.0% | 43.3% | 43.3% | 54 | 2 | 4 | 2.73 | 0.86 | 924 |

Wilson 95% intervals overlap across all three arms on scored accuracy (C0 [54%,77%], C1 [36%,61%], C2 [43%,67%]) —
the point estimates move around, but none of the three arms is cleanly outside another's interval.

## Paired comparisons (`benchagent compare`)

### C0 (dc) vs C1 (scope)
| Metric | both right | dc only | scope only | both wrong | McNemar p |
|---|---|---|---|---|---|
| exact | 11 | 14 | 5 | 30 | 0.064 |
| tool-aware | 17 | 23 | 4 | 16 | **0.00031** |

`dc` wins far more often than it loses on both metrics. The tool-aware gap is the statistically solid one. But see
"Is this really about the scope tool?" below — the exact-match gap (p=0.064, not significant at 0.05) is the more
trustworthy read of "did the scope tool itself help or hurt," because tool-aware scoring changes *what counts as
correct* between arms, not just what the model did (see next section).

### C1 (scope) vs C2 (full)
| Metric | both right | scope only | full only | both wrong | McNemar p |
|---|---|---|---|---|---|
| exact | 12 | 4 | 14 | 30 | **0.031** |
| tool-aware | 14 | 7 | 12 | 27 | 0.359 |

`full` recovers most of what `scope` lost on exact match (significant), but the tool-aware gap isn't significant —
consistent with `full` mainly adding partial credit on scenarios that were already borderline, not a clean win.

### Hidden-under-DC group (12 scenarios DC voltages alone can't resolve)
Tool-aware scoring here is the real point of D-016: `scope`/`full` make 7 of these 12 scenarios **visible**
(`docs/results/week3/visibility.csv`), so `none` is no longer free credit on them — the agent has to actually name
the fault. `dc` still gets `none` for free on all 12 (correct_tool_aware both_right=5, dc_only=7, scope/full
only=0, p=0.0156). That 7-scenario swing is **the scoring working as designed**, not the tools hurting: once a
fault becomes visible, "I don't see anything" stops being an acceptable answer, and the agent fails to correctly
name any of the 7 newly-visible faults. Exact-match on this group doesn't move at all (both_right=5, both_wrong=7,
p=1.0 in every pairing) — the agent neither gains nor loses exact-correct diagnoses here; only the free "none"
credit disappears.

## Measurement cost

| Arm | meas. ratio vs DC baseline | meas. ratio vs tool-matched baseline | mean waveform calls | mean current calls |
|---|---|---|---|---|
| C0 `dc` | 0.70 | 0.70 (same baseline) | — | — |
| C1 `scope` | 0.83 | 0.41 | **0.067** | — |
| C2 `full` | 0.86 | 0.26 | **0** | 0.97 |

The agent uses far fewer measurements than the tool-matched fault-dictionary baselines (which always probe every
node and often every waveform/current too — see `baseline-scope/`, `baseline-full/` from the Task C PR), but that
efficiency comes partly from **not exploring the new tools**: `capture_waveform` was called essentially never
(4 times total across 60 `scope` runs, 0 times across 60 `full` runs) while `measure_current` was adopted
readily (~1 call/run average in `full`). The model treats the scope as basically not worth trying and the current
meter as worth one extra check, but doesn't systematically use either to confirm a diagnosis.

## Is this really about the scope tool? (read before trusting the deltas above)

We pulled the full trace pair for `divider-000` (the simplest scenario in the suite — 2 resistors, fully
DC-visible) across C0 and C1, because it flipped correct→incorrect despite the scope tool never being called on
it (0 waveform calls in either arm, divider-wide). Both traces show the same underlying problem: **the model's
chain-of-thought is unreliable even on trivial Ohm's-law reasoning**, repeatedly contradicting itself about
whether `R1 open`/`R2 open`/`R1 short` would produce the observed 5 V, then landing on whichever guess it rambled
into last. In C0 it measured once and guessed "R2 open" (the known DC-equivalent of the true fault, scored
correct under D-014). In C1 it took one extra, uninformative measurement (`in`, which the netlist already fixes
at 5 V) — not scope-related — rambled through 9,097 completion tokens across 3 steps, and this time guessed
"R1 open" (not the true fault, not its known equivalent — wrong).

**Conclusion: at least part of the swing between arms is the model's reasoning being sensitive to incidental
context changes (how many measurements it happened to take), not a real effect of having a scope available.**
The McNemar p-values above are the right statistical tool for "did these two paired samples differ," but they
can't distinguish "the scope tool caused this" from "an unrelated extra step caused this, and the scope tool
just happened to come with a different prompt/tool-schema that nudged token-level behavior." We don't have a
repeat run at this exact config (v2, full 60, scope/full tool sets) to measure a noise floor the way Task B did
for the dev subset (B1 vs B1-r1, prompt v1, `dc` only, 0/15 flips) — that repeat doesn't transfer to this
condition. Treat the `dc` vs `scope` exact-match comparison (not significant, p=0.064) as the more honest
headline than the tool-aware one (which is dominated by the hidden-under-DC scoring-bar effect explained above,
not model behavior).

## Other patterns worth carrying into Week 4

- **`led_driver` is the weak circuit in every arm** (33%/25%/25% scored acc. in C0/C1/C2) — this predates Task C
  entirely and isn't a tool-set effect. 3 of the 4 `no_diagnosis` runs across all three arms are `led_driver`
  scenarios burning 20k–31k completion tokens in reasoning loops before hitting the text-reply limit. This is a
  qwen3:8b capability gap on transistor-biasing reasoning, not a harness bug.
- **All 5 `llm_error`s across the three arms (1 in C1, 4 in C2) show degraded tok/s (6–10 vs. the normal ~15–17)
  right before failing** — thermal throttling on the fanless Mac pushing a step past the 600 s timeout, the same
  pattern already logged for `4b-think` in Task B (D-015). Not a tool-set effect; accepted hardware noise.
- `full` runs took noticeably longer wall-clock (924 s mean vs. 811 s for `dc`/`scope`) — consistent with more
  `llm_error`s landing in that arm as the laptop ran hotter later in the night.

## Recommendation for Week 4 planning

Don't conclude "scope/current tools don't help" from this alone — the one clean qualitative read we have
(`divider-000`) shows the comparison is contaminated by chain-of-thought instability on even trivial reasoning,
which a single paired run can't separate from a genuine tool effect. Before extending the tool-set experiment:
1. A repeat run (`--repeat 1`) of at least `scope` on the full 60 would give a real noise floor at this config —
   cheap relative to a new experiment, and the single most informative next data point.
2. The winter-break plan already proposes pulling a frontier-model comparison forward (Week 6) — that's a
   stronger, cheaper way to tell "is this qwen3:8b's reasoning ceiling" from "is this a tool-set effect" than
   adding more local-model arms.
3. `led_driver`'s reasoning-loop failures are worth a targeted look (prompt nudge or a lower max_steps for that
   circuit) independent of the tool-set question.
