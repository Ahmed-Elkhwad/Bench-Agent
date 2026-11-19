# Week 2 results: fault-dictionary baseline

Command: `uv run benchagent baseline --scenarios scenarios/generated --out docs/results/week2`
(main @ b48258f, 2026-11-19). Raw rows: `baseline.csv`. `wall_s` varies run to run; everything else is deterministic.

## Scenario suite (seed 0, generator_version 1, frozen per D-009)

| Circuit | none | open | short | wrong_value | swapped | DC-visible | Probe nodes |
|---|---:|---:|---:|---:|---:|---:|---:|
| divider | 1 | 4 | 2 | 5 | 0 | 11 / 12 | 2 |
| led_driver | 1 | 4 | 3 | 3 | 1 | 11 / 12 | 5 |
| opamp_noninv | 1 | 3 | 3 | 2 | 3 | 10 / 12 | 4 |
| rc_filter | 1 | 4 | 3 | 3 | 1 | 8 / 12 | 2 |
| regulator | 1 | 4 | 3 | 3 | 1 | 8 / 12 | 3 |
| **Total** | 5 | 19 | 14 | 16 | 6 | **48 / 60** | |

Non-DC-visible = the 5 healthy boards + 7 faults that leave every probe within 10 mV / 1% (mostly capacitor faults,
which a DC operating point cannot see).

## Baseline accuracy (scored per D-014)

| Group | Correct | Exact label |
|---|---:|---:|
| Overall | 60 / 60 (100%) | 44 / 60 (73%) |
| DC-visible | 48 / 48 (100%) | 39 / 48 (81%) |
| Non-DC-visible | 12 / 12 (100%) | 5 / 12 (42%) |

Every circuit and every fault type is 100% under the scoring rules. Measurements = probe nodes on every scenario
(192 total). Total wall time ≈ 1.5 s, including building the fault dictionary for each circuit.

"Exact label" = predicted type and component equal the injected fault. The gap is not baseline error: those
scenarios have DC-identical alternatives, and the baseline picks the first in catalog order.

## The 16 answers that are correct only via equivalence

DC-visible, an equivalent fault (same probe voltages within tolerance):

| Scenario | Injected | Predicted | Why they look the same |
|---|---|---|---|
| divider-002 | R2 wrong_value | R1 wrong_value | R1×10 and R2×0.1 give the same ratio |
| divider-006 / -007 | R2 open | R1 short | both put `out` at 5 V |
| opamp_noninv-004 | RG↔RL swapped | RG wrong_value | after the swap RG is 4.7k (gain 5.26); RL doesn't affect any probe voltage |
| opamp_noninv-011 | RG open | RF short | both make a unity-gain follower |
| rc_filter-000 | RL open | R1 short | both put `out` at `in` |
| rc_filter-001 | RL short | C1 short | both pull `out` to 0 V |
| rc_filter-011 | RL wrong_value | R1 wrong_value | only the R1:RL ratio is visible |
| regulator-000 | C1 short | RL short | both short `out` to ground |

Not DC-visible, answered `none`: opamp_noninv-009 (RL open), rc_filter-002/-008/-010 (C1 value/open),
regulator-003/-006 (C1 value), regulator-007 (R1↔RL swap moves `out` by 0.8%, under the 1% tolerance).

## What this means for Week 3

- The baseline is at the ceiling, so accuracy can't separate it from the agent (D-010's revisit case). Compare on
  **measurements per scenario** (baseline always measures every probe node) and report **exact-label accuracy** next to
  scored accuracy.
- The 7 hidden faults (mostly C1) are where new agent tools (`capture_waveform`, `measure_current`; D-011) could beat a
  DC-only diagnoser. That is the natural Week 3 experiment.
- 60 scenarios ⇒ about ±12 points 95% CI on accuracy, so only large differences are meaningful.
