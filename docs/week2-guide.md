# Week 2 guide, step by step (no CS background assumed)

**Week 2 goal:** one command creates 50+ broken-circuit "exam questions", each with a sealed answer key. A simple
non-AI program then takes the exam, so we know the score the AI has to beat.

Follow the parts in order. Each step names **which tool** to use, **what the step means**, and **what you should
see**. If what you see is different, check the "If it goes wrong" note for that part. If you're still stuck,
paste the exact error text into a Claude chat in this project.

The technical spec Codex works from is `docs/specs/week2.md`. You don't need to read it closely, but each
part below tells you which section it is.

Time: about 6–10 hours of your time over the week. Most of it is waiting for Codex and reading reviews.

**Tools this week:**

| Tool | Used for | Why this tool |
|---|---|---|
| **Terminal** | Running commands, git, checking results | You see exactly what happens on your Mac |
| **Codex** (Codex CLI in Terminal) | Writing the code for Tasks A–D | Main implementer; it's good at multi-file changes and running the tests itself |
| **Claude** (this project) | Reviewing each PR, accepting decisions, wrap-up | Reads the diff against the spec with fresh eyes; doesn't write code it then reviews |
| **Cursor** (free) | Only tiny fixes, like a typo or one number in a netlist | Free plan is limited; using Codex for a 1-character change is overkill |

---

## Part 0: What we're building, and why (read once, 15 minutes)

### The big picture, as a school-exam analogy

| Exam word | Project word | What it is |
|---|---|---|
| The textbook | **Reference netlist** | The correct circuit design. The agent is allowed to read it. |
| The broken board on the bench | **DUT netlist** (Device Under Test) | The same circuit with one fault secretly added. The simulator runs this one. |
| One exam question | **Scenario** | One DUT plus its answer key, stored in one folder |
| The answer key | **Ground truth** (`truth.json`) | What the fault really is. Only the scorer reads it, *after* the agent answers. |
| The exam paper | **Scenario suite** | All 50+ scenarios together |
| A student who uses a formula sheet | **Baseline diagnoser** | A simple non-AI program that takes the same exam |
| Grading | **Scoring** | Comparing the diagnosis to the answer key |

In Week 1 you made *one* exam question by hand (R2 changed to 1k). Week 2 makes a machine that produces many of them,
fairly and repeatably.

### Key ideas, explained

**Netlist.** A text file that describes a circuit, one part per line. For example, `R2 out 0 10k` means
"resistor R2 sits between node `out` and node `0` (ground) and is 10 kΩ". ngspice reads this file and calculates
every voltage.

**Node.** A point in the circuit where parts connect, like `out` or `base`. It's what you'd touch with a
multimeter probe. "Probe nodes" are the nodes a person could actually touch.

**Fault types we inject:**
- **Open.** A broken connection, like a cracked solder joint. We fake it with a 1 GΩ (billion-ohm) resistor in
  the leg, because a real "nothing" makes the simulator crash.
- **Short.** Two points accidentally connected, like a solder bridge. We fake it with a 1 mΩ resistor between them.
- **Wrong value.** The wrong part was placed, such as 1k instead of 10k. Multipliers are 0.1×, 0.47×, 2.2× and 10×,
  which mimic real mix-ups like the wrong decade or a neighbouring standard value.
- **Swapped.** Two parts were swapped on the board, such as R1 and R2.
- **None.** A healthy board. This checks that the agent doesn't "find" faults that aren't there.

**Seed.** A number that controls the "random" choices. With the same seed, you get exactly the same 60 scenarios
every time, on any computer. This matters because when Week 3 compares two prompts, they must take the *same*
exam. Otherwise you can't tell whether the prompt improved or the exam got easier.

**DC-visible.** Some faults can't be seen with a voltmeter. A capacitor does nothing in a steady (DC) circuit, so
a capacitor that is open or has the wrong value gives *identical* DC voltages. It would be unfair to mark the agent
wrong for those, so the generator checks each scenario and labels it `dc_visible: true/false`.

**Indistinguishable faults.** Sometimes two different faults give identical readings at every probe point. For
example, R1 open at its left leg and R1 open at its right leg look exactly the same. The generator works these out
and writes them into the answer key, so either answer counts as correct.

**Fault dictionary (the baseline).** Before the exam, the program simulates *every possible single fault* and
writes down the voltages each one would produce, like a lookup book. On exam day it measures every node and
looks up the closest match. This is a classic method from 1970s–80s circuit testing. It's cheap and strong. Its
weaknesses are that it measures *everything*, and that it only works when you already have a list of every possible
fault. On real boards you won't have that list. This is where the AI agent can win: fewer measurements, and
reasoning without a complete fault list.

### How the four tasks fit together

```
Task 0: Split roles       "the instrument" becomes three separate boxes: supply, meter, scope
   │
Task A: Circuits          5 circuit designs + "where can I probe" + expected voltages
   │
Task B: Instrument        the simulated multimeter can also measure current, capture waveforms, set the supply
   │
Task C: Fault injector    breaks circuits on purpose, writes 60 scenario folders + answer keys
   │
Task D: Baseline + score  the non-AI program takes the exam; a grader marks it
```

They run **in order**, because each one builds on the previous one. A and B both edit the same file (`sim.py`),
and running them at the same time would cause conflicting edits ("merge conflicts").

---

## Part 1: Get ready (Tool: Terminal, 10 minutes)

**1a. Go to the project and get the latest code.**
```bash
cd ~/"AI bench debugging agent"
git checkout main
git pull
```
- `checkout main` means "switch to the main, official version of the code".
- `pull` means "download any changes from GitHub".
- You should see `Already up to date.` or a short list of files.

**1b. Check everything still works before changing anything.**
```bash
uv run pytest
uv run ruff check .
```
- `pytest` runs all the automatic tests. You should see something like `68 passed, 1 deselected`.
- `ruff` checks code style. You should see `All checks passed!`.
- Why do this first? If something is already broken, you want to know *before* Codex changes things.
  Otherwise you can't tell who broke it.

**1c. Tidy up the old Week 1 branches.**
```bash
git push origin --delete week1-task-b week1-task-c
git fetch --prune
```
- A **branch** is a separate copy of the code where a change is made safely before joining `main`.
  These two are already merged, so they're leftovers.
- If it says `remote ref does not exist`, they're already gone. That's fine.

---

## Part 2: Accept this week's decisions (Tool: Claude, 15 minutes)

Four new decisions are proposed in `docs/decisions.md` (D-008 to D-011). They shape the code, so agree to them
*before* Codex starts. (D-012, splitting the instrument into separate boxes, is already accepted; see Part 2b.)

**Open a new chat in this Claude project** and paste:
```
Read STATUS.md, docs/decisions.md (D-008 to D-011, status "proposed") and docs/specs/week2.md.
Challenge them: is anything here likely to bite me in Week 3 or Week 5? Then mark the ones I accept as
"accepted" in docs/decisions.md.
```

Here's what each decision means in plain words:
- **D-008 (fault modelling).** Opens are 1 GΩ and shorts are 1 mΩ. The trade-off is that an "open" node reads
  ~50 µV instead of exactly 0. That's realistic, because a real multimeter also shows a tiny reading.
- **D-009 (commit the scenarios).** The 60 scenario folders get saved in git. That way the exam is frozen and
  anyone can check your results later.
- **D-010 (fault-dictionary baseline).** This is the stronger baseline described in Part 0, instead of the weaker
  "measure every node, compare" idea in the original plan. Why I'm pushing this: if the baseline is weak, a
  mediocre agent looks good, and your writeup becomes less convincing.
- **D-011 (agent tools frozen this week).** The agent keeps only `get_netlist`, `measure_voltage` and
  `submit_diagnosis`. Adding current and waveform tools is an *experiment* for Week 3, and you want to measure
  its effect. If you add them now, you can't.

---

## How every task works (read once, then repeat it for A, B, C and D)

Each task follows the same five-step loop you used in Week 1:

```
1. Codex writes the code on a new branch     (Tool: Codex)
2. Codex opens a pull request (PR)           (Tool: Codex)
3. Claude reviews the PR                     (Tool: Claude)
4. Fix anything the review finds             (Tool: Codex, same branch)
5. You merge, then check it yourself         (Tool: Terminal)
```

**What's a pull request (PR)?** It's a request on GitHub that says "here are my changes on branch X; please
merge them into main". It shows exactly which lines changed (the **diff**), and CI runs the tests automatically.
Nothing reaches `main` until you merge.

### Step 1–2: Start Codex (Tool: Codex in Terminal)
```bash
cd ~/"AI bench debugging agent"
git checkout main && git pull
codex
```
Then paste the task's prompt (given in each part below). Every prompt follows the same pattern, so Codex always
gets the same rules.

**While Codex works**, it will ask permission to run commands (your org's setting is "approval on-request"):
- **Approve:** `uv run pytest`, `uv run ruff …`, `ngspice …`, `git checkout -b …`, `git add/commit/push`,
  `gh pr create`.
- **Deny, and tell Claude about it:** anything that edits `src/benchagent/safety/` or `tests/safety/`, any
  `rm -rf`, and any `pip install` or `uv add` of a package the task didn't mention.
- If you're unsure, deny it and ask Codex *why* it needs that.

When it finishes, Codex prints a PR link and number, such as `#4`. Write the number down.

### Step 3: Review (Tool: Claude, new chat in this project)
```
Review PR #<N> (branch week2-task-<x>) against docs/specs/week2.md Task <X>.
Check it out in a worktree, run the tests and ruff, check every bullet of the spec, and check that nothing in
safety/ or tests/safety/ changed. Tell me: merge, or the exact changes to ask Codex for.
```
- A **worktree** is a second, temporary copy of the repo folder, so Claude can test the branch without disturbing
  your main folder.
- Why a *new* chat for each review? A fresh chat has no memory of how the code was planned, so it's more likely to
  notice where the code and the spec disagree.

### Step 4: Fix (only if the review asks; Tool: Codex)
In the same Codex session, or a new one, paste:
```
On branch week2-task-<x>, address these review comments, rerun pytest + ruff, and push to the same PR:
<paste Claude's list>
```
Then go back to Step 3 for a quick re-review. One fix round is normal. If you're on round three, ask Claude
whether the spec itself is the problem.

### Step 5: Merge and check (Tool: Terminal)
First, check that CI is green on the PR page. A green tick means GitHub ran the tests on a clean machine and they passed.
```bash
gh pr merge <N> --squash --delete-branch
git checkout main && git pull
uv run pytest
```
- `--squash` combines all of the branch's small commits into one tidy commit on `main`, like Week 1's `(#3)` commits.
- Then run that task's **"Check it yourself"** commands below. Don't skip them, because you should see with your
  own eyes that it works.
- Finally, tick the task in `STATUS.md`, or ask Claude to do it at the end of the review chat.

---

## Part 2b: Task 0, split the instrument into separate boxes (Codex → Claude → you)

**What it changes:** until now the code had one `Instrument` that could set the supply, measure, *and* capture
waveforms, as if your whole bench were a single box. Your lab has separate boxes, maybe from different brands. So
the code gets three "roles", one per box:

| Role | Real-world box | Methods |
|---|---|---|
| `PowerSupply` | bench power supply | `set_supply(volts, current_limit)`, `set_output(on/off)` |
| `Meter` | multimeter (DMM) | `measure_voltage(node)`, `measure_current(part)` |
| `Scope` | oscilloscope | `capture_waveform(node, ...)` |

A **`Bench`** is just a labelled tray holding one of each: `meter` is required, `supply` and `scope` are optional
(so a bench without a scope still works).

**Why the simulation uses one object for all three:** in ngspice, the "supply", "meter" and "scope" are all
looking at the *same* simulated circuit. If you turn the supply up, the meter must read a higher voltage. Using one
simulated object for all three roles makes that automatic. On the real bench in Week 5, each role will be a
different Python object talking to a different physical box, with a small per-model "driver" that knows that
brand's commands.

**Why do it now:** nothing real is built on the old shape yet. After Week 5 it would mean rewriting working code.

**What does *not* change:** the agent's tools, the trace files and the test results. This is a "refactor": same
behaviour, better structure. If any test result changes, something went wrong.

**Codex prompt:**
```
Read AGENTS.md and docs/specs/week2.md. Do Task 0 only (design decision D-012 in docs/decisions.md).
Create branch week2-task-0 from an up-to-date main.
This is a pure refactor: no behaviour change, agent tools and trace format unchanged.
Before finishing, run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` and fix failures.
Then commit, push, and open a PR with `gh pr create`, titled "Week 2 Task 0: split Instrument into PowerSupply/Meter/Scope + Bench".
In the PR description, list every file you changed and how you handled the cli monkeypatch in tests/agent/test_loop.py.
Never modify src/benchagent/safety/ or tests/safety/.
```

**Check it yourself (after merging):**
```bash
uv run pytest
uv run python -c "from benchagent.instruments.sim import sim_bench; from benchagent.circuits import load_reference; b = sim_bench(load_reference('divider')); print(b.meter.measure_voltage('out'), 'V (expect 2.5)'); print(b.meter is b.supply is b.scope)"
```
You should see the same test count as in Part 1b (plus a few new tests), then `2.5 V (expect 2.5)` and `True`.

---

## Part 3: Task A, the circuit library (Codex → Claude → you)

**What it builds:** the 4 new circuits (RC filter, LED driver, linear regulator, op-amp stage) next to the
divider. Each circuit also gets a small "fact sheet" file (`.toml`) that lists:
- which nodes can be probed,
- which parts can be faulted,
- which source is the power supply,
- what each node's voltage *should* be.

**Why it matters:**
- **More variety.** A divider is too easy. The LED driver and regulator have diodes and transistors, which
  behave non-linearly, so the agent has to reason rather than just do Ohm's law.
- **Hiding helper parts from the agent.** It also fixes a hidden **leak**. When we fake an "open" in Task C, the
  DUT gets an extra node named something like `out_open1`. If the simulated meter listed all nodes in an error
  message, the agent would see `out_open1` and get the answer for free. After this task, the meter only shows
  the probe nodes from the fact sheet.

**A note on the op-amp:** ngspice has no built-in op-amp, so the netlist contains a simple *behavioural* model
(a formula: "output = 100,000 × input difference, clipped between 0 V and 10.5 V"). It's idealised. Real op-amps
are messier, which is part of the Week 6 "sim-to-real gap" story.

**Codex prompt:**
```
Read AGENTS.md and docs/specs/week2.md. Do Task A only.
Create branch week2-task-a from an up-to-date main.
Verify each new netlist in ngspice on this machine before writing the expected values.
Before finishing, run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` and fix failures.
Then commit, push, and open a PR with `gh pr create`, titled "Week 2 Task A: circuit library + probe restriction".
In the PR description, list the simulated vs hand-estimated voltages for every circuit, any model parameters
you changed and why, and anything from the spec you could not do.
Never modify src/benchagent/safety/ or tests/safety/.
```

**Check it yourself (after merging):**
```bash
uv run python -c "from benchagent.circuits import list_circuits, load_circuit; [print(n, load_circuit(n).expected) for n in list_circuits()]"
```
You should see 5 lines, one per circuit, with voltages close to these hand estimates:

| Circuit | Expected (roughly) |
|---|---|
| divider | in 5, out 2.5 |
| rc_filter | in 5, out ≈ 4.55 |
| led_driver | base ≈ 0.7, col ≈ 0.1, anode ≈ 2.0 |
| regulator | base ≈ 5.6, out ≈ 4.9 |
| opamp_noninv | inm ≈ 1.0, out ≈ 3.0 |

Want to understand one? Ask Claude: "explain the LED driver netlist line by line." It's a good way to learn to read netlists.

**If it goes wrong:**
- "Singular matrix" or "timestep too small": a model didn't converge. Ask Codex to try the fallback described in
  the spec.
- Numbers far from the table: ask Claude whether the circuit or the hand estimate is wrong. The estimates are
  rough, so ±5% is fine.

---

## Part 4: Task B, finish the simulated instrument (Codex → Claude → you)

**What it builds:** in Week 1, the fake multimeter could only measure voltage. The other three methods said
"Week 2". Now:
- **`measure_current("R1")`** gives the current through a part, in amps. It's like breaking the circuit and
  putting an ammeter in series, except in simulation it's free.
- **`capture_waveform("out", ...)`** gives the voltage over time just after power-on. It's like an oscilloscope.
  This is the only way to see capacitor faults, because a capacitor shows itself in how *fast* the voltage
  rises, not where it ends up.
- **`set_supply(volts, current_limit)`** is like turning the bench power supply's knob.

- **`set_output(on/off)`** is like pressing the supply's Output button. Week 5 safety needs this ("supply off at
  start and on any error").

**Why it matters:** these are the methods of the three roles from Task 0 (`PowerSupply`, `Meter`, `Scope`). In
Week 5, each *real* box gets a backend with the same methods for its role. Because the agent only talks to the
roles, it won't know or care whether it's talking to ngspice or a Rigol supply plus a Keysight meter. This is the
"pluggable" part of the architecture.

**Safety note:** in simulation, `set_supply` only *records* the current limit and doesn't enforce it. That's
deliberate. Enforcement belongs to the protected `safety/` layer in Week 5, which wraps every backend, so there's
one place to trust. Don't let anyone (Codex included) add safety logic here.

**Codex prompt:** the same as Task A, but with `Task B`, `week2-task-b`, and the title "Week 2 Task B: SimBackend
current, waveform, supply". In the PR description, ask for: "the real ngspice output format you found, which method
you used for waveforms and why, and the sign convention".

**Check it yourself:**
```bash
uv run python -c "
from benchagent.circuits import load_circuit
from benchagent.instruments.sim import SimBackend
c = load_circuit('divider')
m = SimBackend(c.netlist, probe_nodes=c.probe_nodes, supply=c.supply)
print('I(R1) =', m.measure_current('R1'), 'A   (expect ~0.00025)')
m.set_supply(10, 0.1)
print('out at 10 V =', m.measure_voltage('out'), 'V   (expect 5.0)')
"
```
If Codex named things slightly differently, the PR description will say so. Adjust the command, or ask Claude for
the right one.

---

## Part 5: Task C, the fault injector and scenario generator (Codex → Claude → you)

**What it builds:** the core of Week 2.
1. **Catalog.** For each circuit, it lists *every* single fault that could happen: each part open, shorted,
   wrong value or swapped.
2. **Injector.** It takes the reference netlist text and edits it to add one fault. It's a pure text edit, with no
   randomness and no simulation.
3. **Generator.** It uses the seed to pick 12 scenarios per circuit (11 faults plus 1 healthy board), spreading
   them evenly across fault types. It writes each one to a folder with `dut.cir` and `truth.json`, plus an
   `index.json` table of contents.

**Codex prompt:** the same pattern again, with `Task C`, `week2-task-c`, and the title "Week 2 Task C: fault
injector + scenario generator". In the PR description, ask for: "the counts table from gen-scenarios, the number of
non-DC-visible scenarios, and any catalog faults that failed to simulate".

**Run it (Tool: Terminal). This is your Week 2 deliverable:**
```bash
uv run benchagent gen-scenarios --seed 0 --per-circuit 12 --out scenarios/generated
```
You should see a table with 5 circuits × fault types, a total of 60, and a line like "DC-visible: 5x / 60".
The 5 healthy boards count as "not visible", because there's nothing to see.

**Look at one exam question:**
```bash
ls scenarios/generated | head
cat scenarios/generated/divider-001/dut.cir
cat scenarios/generated/divider-001/truth.json
```
Here's how to read `truth.json`:
- `fault` is the answer: type, component, and detail (which pin, or which value it became).
- `expected` and `dut` are the healthy and faulty voltages at each probe node. Compare them to see how the fault
  shows up.
- `dc_visible` says whether a voltmeter could detect it at all.
- `indistinguishable_from` lists other answers that also count as correct.

**Prove it's repeatable** (this is what "seeded" means in practice):
```bash
uv run benchagent gen-scenarios --seed 0 --per-circuit 12 --out /tmp/check --force
diff -r scenarios/generated /tmp/check && echo "IDENTICAL"
```
You should see `IDENTICAL`. If you change `--seed 0` to `--seed 1`, you get a different but equally fair exam.

**Save the exam in git** (decision D-009):
```bash
git checkout -b week2-scenarios
git add scenarios/generated
git commit -m "Week 2: 60 seeded scenarios (seed 0)"
git push -u origin week2-scenarios
gh pr create --fill
gh pr merge --squash --delete-branch
git checkout main && git pull
```
Why a branch even for this? The rule is that every change to `main` goes through a PR, so CI checks it.

**Challenge for you:** 60 questions sounds like plenty, but it isn't for comparing small differences. With 60
questions, an agent scoring 60% could really be anywhere from ~47% to ~72%. So in Week 3, a prompt change that
moves accuracy by 5 points is probably noise. Generating more scenarios is free. Running the LLM on them isn't,
at ~1–2 minutes each. We'll decide the Week 3 suite size from the baseline numbers. For now, 60 is the right
start.

---

## Part 6: Task D, the baseline and the grader (Codex → Claude → you)

**What it builds:**
- **Scorer (`score`).** It compares a diagnosis to `truth.json` and says correct or incorrect. It's forgiving
  about format: `"r2"`, `"R2"` and `"resistor R2"` all count. It also accepts any answer from
  `indistinguishable_from`. The Week 3 eval harness builds on this.
- **Baseline.** The fault-dictionary program from Part 0. It never reads `truth.json`.
- **`run --scenario`.** This lets you point the AI agent at a scenario folder. After the agent finishes, it
  prints the true answer and whether the agent got it right. The order is important: the answer key is opened
  only *after* the agent has submitted, and there's a test that proves it.

**Codex prompt:** the same pattern, with `Task D`, `week2-task-d`, and the title "Week 2 Task D: baseline diagnoser
+ scoring + run --scenario". In the PR description, ask for: "the baseline accuracy table, and every scenario the
baseline got wrong, with a one-line reason".

**Run the baseline (Tool: Terminal):**
```bash
uv run benchagent baseline --scenarios scenarios/generated --out docs/results/week2
```
You should see accuracy overall, per circuit, per fault type, and for DC-visible scenarios only. It also writes
`docs/results/week2/baseline.csv`, which you can open in Numbers or Excel.

**How to read the result:**
- Expect very high accuracy (≥ 90%) on DC-visible scenarios, and a measurement count equal to the number of probe
  nodes on every scenario.
- That's not bad news for the AI. It sets the bar: the agent's job is to match this accuracy with *fewer*
  measurements, and later to work on real boards, where there's no complete fault dictionary.
- If the baseline gets something wrong, look at that scenario's `truth.json` with Claude. These are often the
  most interesting exam questions.

---

## Part 7 (optional, 20 minutes): first AI test on the new exam (Tool: Terminal)

This isn't required for Week 2, but it shows early what Week 3 will look like. Use the **4b** model, which is about
2× faster:
```bash
uv run benchagent run --config configs/ollama-qwen3-4b.toml --scenario scenarios/generated/led_driver-002
```
Try 3 scenarios: one easy (divider), one transistor (led_driver), and one op-amp. Note correct or incorrect, the
steps, and the time. Don't tune anything yet. Changing one variable at a time is Week 3's job. Just look at one
trace with Claude ("why did it get this wrong?").

---

## Part 8: Wrap up the week (Tool: Claude, 20 minutes)

**8a.** Save the baseline results:
```bash
git checkout -b week2-results
git add docs/results/week2
git commit -m "Week 2: baseline results"
git push -u origin week2-results && gh pr create --fill && gh pr merge --squash --delete-branch
git checkout main && git pull
```

**8b.** In a new Claude chat in this project, paste:
```
Week 2 is merged. Read STATUS.md, docs/decisions.md, docs/results/week2/baseline.csv and
scenarios/generated/index.json. Write a short docs/results/week2/README.md (scenario counts, baseline accuracy
tables, what the baseline got wrong and why), update STATUS.md, and tell me what to decide before Week 3.
```

**Week 2 is done when all of these are true:**
- [ ] Tasks A–D are merged, and CI is green on `main`.
- [ ] `gen-scenarios --seed 0` produces 60 scenarios (50+ ✓), and they're committed.
- [ ] Regenerating gives `IDENTICAL`.
- [ ] Baseline results are in `docs/results/week2/`.
- [ ] `STATUS.md` and `docs/decisions.md` are updated.
- [ ] Nothing in `safety/` or `tests/safety/` was touched. Check with:
  ```bash
  git log --oneline -- src/benchagent/safety tests/safety
  ```
  It should show only the Day 1 skeleton commit.

---

## Glossary (new words this week)

| Word | Meaning |
|---|---|
| Ground truth | The real, known answer for a scenario, recorded when the fault was created |
| Scenario | One faulty circuit plus its ground truth, stored in one folder |
| Seed | A number that makes "random" choices repeatable |
| Stratified sampling | Picking evenly from each category (each fault type), so one type doesn't dominate by chance |
| Catalog | The complete list of every single fault possible in a circuit |
| Fault dictionary | The catalog plus the simulated voltages for each fault. A lookup book. |
| DC | Steady-state, "after everything settles" voltages. What a multimeter reads. |
| Transient / waveform | Voltage over time. What an oscilloscope shows. |
| Behavioural model | A part described by a formula instead of real transistors inside |
| Package data | Non-code files (like `.cir` and `.toml`) that get installed together with the Python code |
| Diff | The exact lines that changed between two versions |
| Squash merge | Turning all of a branch's commits into one commit on `main` |
| Leak | Any way the agent could see the answer without diagnosing it, such as a fault node's name in an error message |
