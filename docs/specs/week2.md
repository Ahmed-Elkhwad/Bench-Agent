# Week 2 spec: instrument interface, circuits, fault injector, baseline

Goal: one command generates 50+ seeded fault scenarios across 5 circuits, each with recorded ground truth.
A non-LLM baseline diagnoser runs over all of them and reports its accuracy.
Read `AGENTS.md` first. All hard rules apply (never touch `safety/` or `tests/safety/`).

Work is split into five tasks (0, A, B, C, D). Each one is a branch and a PR, done in order. Do only the task you're asked to do.
The beginner walkthrough for the owner is `docs/week2-guide.md`.

---

## Key design rules (apply to all tasks)

1. **The agent must never see the fault.** This extends the Week 1 reference-vs-DUT rule. Fault injection adds
   helper elements (`ROPEN_*`, `RSHORT_*`) and helper nodes (`*_open*`) to the DUT netlist. `SimBackend`
   must only expose the **reference's** probe nodes and elements. That applies to measurement results,
   error messages, and `valid_nodes` lists. Otherwise an error message would leak the answer.
2. **Ground truth stays out of the agent's reach.** `truth.json` is read only by the scorer and the CLI's summary
   *after* a run ends. It is never passed to `run_agent`.
3. **Deterministic.** The same `--seed` must produce byte-identical scenario files. Use `random.Random(seed)`,
   never the global `random`. Write JSON with sorted keys and a fixed indent. Round floats in JSON to 4
   significant figures, so that small ngspice version differences between the Mac and CI don't change files.
4. **Fault modelling** (decision D-008): an open is a 1 GΩ resistor in series with one pin, and a short is
   a 1 mΩ resistor across two pins. Real gaps make the matrix singular. Keep the netlist title line first,
   because SPICE ignores line 1.
5. **Agent tools are unchanged this week** (D-011). The agent still has only `get_netlist`, `measure_voltage` and
   `submit_diagnosis`. Exposing current and waveform tools is a Week 3/4 experiment.
6. **No safety code.** `set_supply` in the sim only records state. Limit enforcement is the protected safety layer's
   job in Week 5.
7. **Instrument roles** (D-012). There is no single `Instrument` any more. Code talks to a `Bench` with a `meter`,
   an optional `supply` and an optional `scope`. Wherever a task below says "`SimBackend` method X", it means the
   role method X on `SimBackend`.

---

## Task 0: split `Instrument` into roles (`PowerSupply`, `Meter`, `Scope`, `Bench`)

Pure refactor: **no behaviour change**, no new features. Every existing test must still pass (after renames).

- `src/benchagent/instruments/base.py`: replace `Instrument` with three ABCs and a dataclass:
  ```python
  class PowerSupply(ABC):
      @abstractmethod
      def set_supply(self, volts: float, current_limit: float) -> None: ...
      @abstractmethod
      def set_output(self, enabled: bool) -> None: ...   # False = output off (0 V)

  class Meter(ABC):                                       # a DMM
      @abstractmethod
      def measure_voltage(self, node: str) -> float: ...
      @abstractmethod
      def measure_current(self, element: str) -> float: ...

  class Scope(ABC):
      @abstractmethod
      def capture_waveform(self, node: str, t_stop: float, t_step: float) -> list[tuple[float, float]]: ...

  @dataclass(frozen=True)
  class Bench:
      meter: Meter
      supply: PowerSupply | None = None
      scope: Scope | None = None
  ```
  Keep the existing docstrings (units!). In `Meter.measure_current`'s docstring note that on a real board this
  needs the circuit broken and the meter in series, so it may be unavailable in human-probe mode.
  Delete `Instrument` completely (no alias), so nothing keeps depending on the old shape.
- `src/benchagent/instruments/sim.py`: `class SimBackend(PowerSupply, Meter, Scope)`, unchanged behaviour.
  Add a `set_output` stub that raises `NotImplementedError("Week 2")` like the other stubs (Task B implements it).
  Add `sim_bench(dut_netlist: str, **kwargs) -> Bench` that builds **one** `SimBackend` and returns
  `Bench(meter=sim, supply=sim, scope=sim)`. One shared object is deliberate: all roles see the same circuit.
- `agent/tools.py`, `agent/loop.py`: take a `Bench` instead of an `Instrument`; `measure_voltage` calls
  `bench.meter.measure_voltage`. **Agent tools and the trace format are unchanged** (D-011).
- `cli.py run`: build the bench with `sim_bench(...)`. Keep the `SimBackend` name importable from `cli` or update
  the monkeypatch in `tests/agent/test_loop.py` accordingly (say which in the PR).
- Tests: update `tests/instruments/test_sim.py` and `tests/agent/test_loop.py` (`FakeInstrument` → a `FakeMeter`
  wrapped in `Bench(meter=...)`). Add: each ABC can't be instantiated; `sim_bench` returns a bench whose three
  fields are the same object (`is`); `Bench(meter=m)` has `supply is None` and `scope is None`.
- Update the `instruments/` row of the architecture table in **both** `AGENTS.md` and `CLAUDE.md` (keep them in sync).
- Do **not** touch `safety/` or `tests/safety/`.

---

## Task A: circuit library + metadata + probe restriction

Files:
- `src/benchagent/circuits/<name>.cir` holds 5 reference netlists: `divider` (exists), `rc_filter`, `led_driver`,
  `regulator`, `opamp_noninv`. Netlists are below. **Verify every one in ngspice on this machine.** If one doesn't
  converge or is far from the hand estimate, adjust the model parameters (not the topology) and say so in the PR.
- `src/benchagent/circuits/<name>.toml` is hand-written metadata:
  ```toml
  description = "5 V resistive divider"
  supply = "V1"                      # the source set_supply() controls
  probe_nodes = ["in", "out"]        # what a person could touch with a probe (never subcircuit-internal nodes)
  fault_targets = ["R1", "R2"]       # components the injector may fault (never sources)
  [expected]                         # DC volts at each probe node, from simulating the reference
  in = 5.0
  out = 2.5
  ```
  Both files must ship as package data, the way `divider.cir` does.
- `src/benchagent/circuits/__init__.py`:
  - Add `@dataclass(frozen=True) CircuitInfo(name, description, supply, probe_nodes: tuple[str, ...],
    fault_targets: tuple[str, ...], expected: dict[str, float], netlist: str)`.
  - Add `load_circuit(name) -> CircuitInfo` and `list_circuits() -> list[str]`.
  - Keep `load_reference(name)` working.
- `SimBackend.__init__(self, dut_netlist, probe_nodes: Sequence[str] | None = None, probe_elements: Sequence[str] | None = None)`.
  When `probe_nodes` is given, only those nodes (plus `"0"`) can be measured, and `UnknownNodeError.valid_nodes`
  lists only them. `None` keeps the Week 1 behaviour, for backward compatibility.
- `cli.py run`: build `SimBackend` with the circuit's `probe_nodes`.

Reference netlists. Hand estimates are in comments, so record the simulated values in `[expected]`:
```spice
* RC low-pass filter with load
V1 in 0 DC 5
R1 in out 1k
C1 out 0 1u
RL out 0 10k
.end
* in=5, out≈4.545. Probe: in, out. Targets: R1, C1, RL
```
```spice
* LED driver, NPN low-side switch, logic-high input
V1 vcc 0 DC 5
VCTL ctl 0 DC 3.3
RB ctl base 4.7k
Q1 col base 0 QNPN
RLED vcc anode 220
D1 anode col LEDRED
.model QNPN NPN(IS=1e-14 BF=200 VAF=100)
.model LEDRED D(IS=1e-22 N=1.6 RS=2)
.end
* base≈0.7, col≈0.1 (saturated), anode≈2.0 (LED ≈1.9 V, ≈13 mA). Probe: vcc, ctl, base, col, anode.
* Targets: RB, RLED, D1, Q1. Supply: V1
```
```spice
* Zener + emitter-follower linear regulator
V1 vin 0 DC 12
R1 vin base 1k
DZ1 0 base DZ5V6
Q1 vin base out QNPN
RL out 0 2.2k
C1 out 0 10u
.model QNPN NPN(IS=1e-14 BF=200 VAF=100)
.model DZ5V6 D(IS=1e-14 BV=5.6 IBV=5m)
.end
* base≈5.6, out≈4.9. Probe: vin, base, out. Targets: R1, DZ1, Q1, RL, C1
```
```spice
* Non-inverting op-amp stage, gain 3
V1 vcc 0 DC 12
VSIG vin 0 DC 1
X1 vin inm out vcc 0 OPAMP
RF out inm 20k
RG inm 0 10k
RL out 0 4.7k
.subckt OPAMP inp inn out vcc vee
RIN inp inn 10Meg
B1 int vee V = min(max(1e5*(V(inp)-V(inn)), 0), V(vcc)-V(vee)-1.5)
ROUT int out 50
.ends
.end
* inm≈1.0, out≈3.0. Probe: vcc, vin, inm, out (NOT x1.* internals). Targets: RF, RG, RL. Supply: V1
* If min/max causes convergence trouble, switch to a smooth tanh clamp and note it in the PR.
```
Resistor values are deliberately unequal so that "swapped" faults are visible.

Tests (`tests/circuits/`, ngspice-marked where they simulate):
- All 5 circuits load, and their metadata is consistent: every probe node exists in the sim output, every fault
  target is an element in the netlist, and the supply is a V element.
- Simulating each reference matches its `[expected]` within 1%.
- Hand-calculated checks: divider out = 2.5, RC out ≈ 4.545, op-amp out ≈ 3.0 (±2%).
- `SimBackend` with `probe_nodes`: a hidden DUT node (for example `out_open1`) raises `UnknownNodeError`, and its
  `valid_nodes` doesn't contain it.

---

## Task B: finish `SimBackend` (current, waveform, supply)

- `ngspice.py`: add `run_op_full(netlist) -> OpResult(voltages: dict, currents: dict)` and keep `run_op`
  returning voltages only. Get element currents with `.options savecurrents` (for R, C, D, Q, X) plus
  `<v>#branch` for sources. **Check the real `print all` output format first** and save a new fixture.
  Note that the Week 1 parser would currently mistake `@r1[i]` lines for node voltages, so they must be split out.
- `measure_current(element)` returns amperes, rounded to 4 significant figures. It's case-insensitive. Only
  `probe_elements` are allowed when that list is given; the default is the circuit's components, fault
  helpers excluded.
  - Sign convention: for 2-terminal parts, positive means current flowing from the first-listed node to the
    second. For Q, report collector current, positive into the collector. For V sources, positive means the
    source is *delivering* current, so negate SPICE's branch current.
  - Document all of this in the docstring.
- `capture_waveform(node, t_stop, t_step)` models a power-on step response. Rewrite the supply line so it
  steps from 0 to its DC value at t=0 (`PULSE(0 <V> 0 1u 1u <big> <big>)`), then run `.tran t_step t_stop`
  and return `[(t, v), …]`. Raise `ValueError` if `t_stop / t_step > 10_000`. Use `wrdata` or `print`, whichever
  parses more cleanly on this machine. Say which in the PR.
- `set_supply(volts, current_limit)` rewrites the supply source's DC value in the DUT and clears cached results.
  It stores `current_limit` and does **not** enforce it (see rule 6). `SimBackend` needs to know the supply
  name, so add an optional `supply: str | None` init argument. Calling `set_supply` without it raises.
- `set_output(enabled)` (from Task 0): `False` makes the supply source 0 V (remember the last set value);
  `True` restores it. Clears cached results. Default state at construction is **on** in the sim, so existing
  scenarios behave as before (the real-hardware "off at startup" rule is the safety layer's job in Week 5).
- Faulted DUTs must still work: measurements go through the same probe filtering.

Tests (`tests/instruments/`):
- Parser tests on the new fixture.
- Divider: I(R1) ≈ 0.25 mA, and I(V1) ≈ +0.25 mA (positive, because it's delivering).
- LED driver: I(D1) ≈ 13 mA (±20%).
- RC filter: the waveform at `out` reaches ≈63% of final value near τ = (R1‖RL)·C1 ≈ 0.909 ms (±10%).
- `set_supply(10, 0.1)` on the divider makes `out` read 5.0.
- `set_output(False)` makes `out` read ≈0; `set_output(True)` brings back the last set value.
- Through `sim_bench`: `bench.supply.set_supply(10, 0.1)` changes `bench.meter.measure_voltage("out")` (shared state).
- A hidden element (`ROPEN_1`) is rejected.

---

## Task C: fault injector + scenario generator

`src/benchagent/faults/`:
- `@dataclass(frozen=True) Fault(type: "open"|"short"|"wrong_value"|"swapped"|"none", component: str,
  detail: dict)`. Examples of `detail`: `{"pin": 1}`, `{"pins": [0, 2]}`, `{"from": "10k", "to": "1k",
  "factor": 0.1}`, `{"with": "R2"}`.
- `catalog(circuit: CircuitInfo) -> list[Fault]` is the complete, ordered list of single faults:
  - R and C: `open` on each pin, `short`, `wrong_value` with factor in `(0.1, 0.47, 2.2, 10)`, and `swapped` with
    each other same-kind target whose value differs.
  - D: `open` (pin 0), `short`.
  - Q: `open` on each of C, B, E, plus `short` C-E and B-E.
  - X (op-amp) and V sources are never targets.
- `inject(netlist: str, fault: Fault) -> str` is a pure text transform.
  - open: rename that pin's node to `<node>_open<k>` and add `ROPEN_<k> <node>_open<k> <node> 1G`.
  - short: add `RSHORT_<k> <a> <b> 1m`.
  - wrong_value: replace the value token.
  - swapped: exchange the two value tokens.
  - none: return the netlist unchanged.
  - Must handle SPICE value suffixes (`k`, `meg`, `u`, `m`, `n`, `p`). Mind that `m` is milli and `meg` is mega.
    Add a `parse_value`/`format_value` pair with tests.
- `simulate_probes(netlist, circuit) -> dict[str, float]` returns DC voltages at the probe nodes only.

`src/benchagent/faults/generate.py`, `generate(seed: int, per_circuit: int, out_dir: Path) -> list[Path]`:
- For each circuit (sorted by name), simulate every catalog fault once. Drop faults whose simulation fails, and
  log them. This gives a per-circuit *fault dictionary* `{fault: probe_voltages}`. Cache it in memory.
- Each circuit gets 1 `none` scenario plus `per_circuit - 1` faults sampled with `random.Random(seed)`. Make them
  **stratified by fault type**: shuffle within each type, then round-robin across types, so each type
  appears before any repeats.
- Write `out_dir/<circuit>-<nnn>/dut.cir` (the injected netlist) and `out_dir/<circuit>-<nnn>/truth.json`:
  ```json
  {"scenario_id": "rc_filter-003", "circuit": "rc_filter", "seed": 0, "generator_version": 1,
   "fault": {"type": "open", "component": "C1", "detail": {"pin": 0}},
   "expected": {...reference probe volts...}, "dut": {...faulted probe volts...},
   "max_abs_delta_v": 0.0001, "dc_visible": false,
   "indistinguishable_from": [{"type": "wrong_value", "component": "C1", "detail": {...}}]}
  ```
  - `dc_visible`: true if any probe node differs from expected by more than `max(10 mV, 1%)`.
  - `indistinguishable_from` lists other catalog faults whose probe voltages match this DUT within the same
    tolerance. The scorer accepts these, because no DC measurement could tell them apart.
- Write `out_dir/index.json` with the seed, the generator version, and the list of scenario ids with type,
  component and `dc_visible`.
- CLI: `benchagent gen-scenarios --seed 0 --per-circuit 12 --out scenarios/generated`. It prints a table of counts
  per circuit × fault type, plus how many are DC-visible. It refuses to overwrite a non-empty `--out` unless
  `--force` is given.

Tests (`tests/faults/`):
- Value parse/format round-trips, including `1m` vs `1meg`.
- `inject` for each fault type on the divider gives the expected text. Injected DUTs simulate.
- Divider R2 wrong_value ×0.1 gives out ≈ 0.4545 (the Week 1 result).
- Determinism: generating twice into two temp dirs gives byte-identical trees.
- `generate(seed=0, per_circuit=12)` gives at least 50 scenarios, at least 45 of them `dc_visible`, with every fault
  type present.
- No `truth.json` content appears in any `dut.cir`.

---

## Task D: baseline diagnoser + scoring + `run --scenario`

- `src/benchagent/eval/scoring.py` provides `score(diagnosis: dict | None, truth: dict) -> bool`.
  - Truth `none`: correct if the predicted fault_type is `none`.
  - Otherwise the fault_type must match, and the component must match, case-insensitive, after extracting
    component refs with a regex like `[A-Za-z]+\d+`.
  - `swapped` is correct if the predicted refs are a non-empty subset of the swapped pair.
  - Any entry in `indistinguishable_from` is also accepted.
  - Week 3 will extend this file, so keep it pure and well tested.
- `src/benchagent/eval/baseline.py` holds the **fault-dictionary baseline** (D-010):
  1. Measure every probe node of the DUT through a `SimBackend`. The measurement count is the number of probe nodes.
  2. If every node is within tolerance of `expected`, predict `none`.
  3. Otherwise predict the catalog fault whose dictionary voltages are closest. Use the sum over nodes of
     `((v_meas - v_cand) / max(|v_cand|, 0.1))²`, and break ties by catalog order.

  It reads only the reference circuit, the catalog, and its own measurements, never `truth.json`.
  Return a dict shaped like an agent diagnosis, plus `measurements`.
- CLI: `benchagent baseline --scenarios scenarios/generated --out docs/results/week2`. It writes `baseline.csv`
  (scenario_id, circuit, true type/component, predicted type/component, correct, measurements, dc_visible,
  wall_s) and prints accuracy overall, per circuit, per fault type, and for DC-visible scenarios only.
- CLI: `benchagent run --config … --scenario scenarios/generated/<id>` as an alternative to `--circuit/--dut`.
  It reads the circuit name from `truth.json`. **After** the run, it prints `Ground truth:` and `Correct: yes/no`
  using `score`. The truth file must be opened only after `run_agent` returns.

Tests (`tests/eval/`):
- Scoring: exact match, case-insensitivity, `"R1 and R2"` for a swap, an indistinguishable fault accepted,
  a wrong type rejected, `none` handled, and `None` diagnosis gives `False`.
- The baseline gets the divider R2 ×0.1 case right with 2 measurements.
- Across the generated suite, the baseline's DC-visible accuracy is ≥ 90%. If it isn't, report the failures in
  the PR rather than tuning the test down.
- `run --scenario` with a `FakeBackend` never opens `truth.json` before `run_agent` returns. Check this with a
  monkeypatched `open`/`read_text` or a call-order recorder.
