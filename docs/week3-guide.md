# Week 3 guide, step by step

**Week 3 goal:** the AI takes the whole 60-question exam with one command and gets graded with fair metrics. Then you
run two clean experiments: (1) which model to use while developing, and (2) whether a scope and a current meter help
the AI find faults.

Follow the parts in order. Copy commands from **this file** (open it in Cursor or on GitHub), not from a PDF or a
chat window, because those can break long lines.

The technical spec Codex works from is `docs/specs/week3.md`. The decisions behind it are D-015 and D-016 in
`docs/decisions.md`; both are already accepted, so there's nothing to decide before you start.

| Part | What | Tool | Your time | Laptop time |
|---|---|---|---|---|
| 1 | Merge the plan, set Ollama's context window, re-check 4b | Terminal | 40 min | 15 min |
| 2 | Task A: exam runner | Codex → Claude → you | 1–2 h | 5 min |
| 3 | Task B: which model to develop with | Codex → Claude → you | 1 h | 4–5 h, unattended |
| 4 | Task C: scope + current meter | Codex → Claude → you | 1–2 h | 3 overnight runs |
| 5 | Wrap up | Terminal + Claude | 30 min | none |

---

## Part 0: Why this week looks like this (read once, 10 minutes)

- **The baseline scored 60/60.** So "accuracy" alone can't show the AI is better. We also measure:
  - **exact accuracy**: did it name the *actual* injected fault, not just a lookalike?
  - **measurements**: did it need fewer than the baseline (which always measures every node)?
  - **tool-call rate**: did it actually use the tools? In Week 2 Part 7, 2 of 3 runs with 4b never did.
- **The context window** is how much text the model can "see" at once: instructions, circuit, measurements so far,
  and its own thinking. Ollama's default on your Mac is probably 4096 tokens. Both failed 4b runs in Week 2 used
  over 6,000 tokens on their first step, and the one that worked used about 3,600. So the model probably forgot its
  own tools halfway through thinking. Part 1 fixes that before anything else runs.
- **One full exam with 8b takes 2–7 hours.** Task A saves every finished scenario. If the laptop sleeps or you press
  Ctrl-C, run the same command again and it continues where it stopped.
- **The dev subset** (`scenarios/dev-v1.txt`, 15 scenarios) is for quick checks, about 1 hour with 8b. It's like
  practice questions: fine for deciding what to try, never for final claims. Final claims always use all 60.
- **One variable at a time.** Task B changes only the model or the thinking setting. Task C changes only the tools.
  Task C uses a new prompt (v2) in *all* its runs, because the old prompt says "measure node voltages", which would
  push the AI away from the new tools.
- **Noise floor.** The same model on the same scenario doesn't always give the same answer. Task B runs one setup
  twice to see how many answers flip by chance. A later difference smaller than that isn't real.

---

## Part 1: Get ready (Tool: Terminal, 40 minutes)

**1a. Merge the plan into `main`.** Codex always starts from `main`, so the plan has to be there first.
```bash
cd ~/"AI bench debugging agent"
git checkout week3-plan
git push -u origin week3-plan
gh pr create --fill
```
Open the PR link it prints, wait for the green CI tick (a few minutes), then:
```bash
gh pr merge --squash --delete-branch
git checkout main && git pull
uv sync --extra dev
uv run pytest
ollama list
```
You should see `201 passed, 1 deselected`, and `qwen3:4b` and `qwen3:8b` in the list.

**1b. Set Ollama's context window to 16384 tokens.** Pick one way:
- **Ollama app (preferred, survives restarts):** click the Ollama icon in the menu bar → Settings → set
  **Context length** to **16k**.
- **If there's no such setting:** quit the Ollama app, run the line below, then reopen the app. This one is lost when
  the Mac restarts, so run it again after every restart.
  ```bash
  launchctl setenv OLLAMA_CONTEXT_LENGTH 16384
  ```

Check it:
```bash
ollama run qwen3:8b "say hi"
ollama ps
```
The `CONTEXT` column should say `16384`. If there's no such column, paste the `ollama ps` output into a Claude chat.
Don't go higher than 16k: it uses about 2 GB extra memory, and 32k would squeeze the 16 GB Mac.
From Task A on, the exam runner also prints a loud `WARNING` if the context is smaller, so you can't forget.

**1c. Re-check 4b on the 3 Week 2 scenarios (about 15 minutes).**
```bash
uv run benchagent run --config configs/ollama-qwen3-4b.toml --scenario scenarios/generated/divider-000
uv run benchagent run --config configs/ollama-qwen3-4b.toml --scenario scenarios/generated/led_driver-002
uv run benchagent run --config configs/ollama-qwen3-4b.toml --scenario scenarios/generated/opamp_noninv-011
```
For each, write down: Correct (yes/no), Steps, Measurements, Time. In Week 2 it was 1 of 3 correct, and two runs made
no tool calls at all. You'll paste these numbers to Claude in Part 3.

**1d. Before any long run this week:** plug in the charger, close heavy apps, and start the command with
`caffeinate -i` (keeps the Mac awake exactly as long as the command runs). Don't let Codex work at the same time as a
run: both share the laptop, and the timing numbers get skewed.

---

## How every task works (same for A, B and C)

```
1. Codex writes the code on a new branch     (Tool: Codex)
2. Codex opens a pull request (PR)           (Tool: Codex)
3. Claude reviews the PR                     (Tool: Claude, new chat)
4. Fix anything the review finds             (Tool: Codex, same branch)
5. You merge, then check it yourself         (Tool: Terminal)
```

**Step 1–2.** Start Codex:
```bash
cd ~/"AI bench debugging agent" && git checkout main && git pull && codex
```
Paste the task's prompt (in each part below). When Codex finishes, write down the PR number it prints (e.g. `#12`).

Approving Codex's commands (your org makes it ask first):
- **Approve:** `uv run pytest`, `uv run ruff …`, `ngspice …`, `git checkout -b …`, `git add/commit/push`,
  `gh pr create`, and in Task B only, `curl` to `localhost:11434` (your own Ollama).
- **Deny, then tell Claude:** anything touching `src/benchagent/safety/`, `tests/safety/` or `scenarios/generated/`;
  `rm -rf`; `pip install` or `uv add` (this week needs no new packages); any other network command.
- Unsure? Deny it and ask Codex why it needs it.

**Step 3.** In a **new** Claude chat in this project, paste:
```
Review PR #<N> (branch week3-task-<x>) against docs/specs/week3.md Task <X>.
Check it out in a worktree, run pytest and ruff, check every bullet of the spec, and check that nothing in
src/benchagent/safety/, tests/safety/ or scenarios/generated/ changed. Tell me: merge, or the exact changes to ask Codex for.
```
A fresh chat hasn't seen the planning, so it's better at spotting where code and spec disagree.

**Step 4 (only if the review asks).** In Codex:
```
On branch week3-task-<x>, address these review comments, rerun pytest + ruff, and push to the same PR: <paste Claude's list>
```
Then back to step 3. One fix round is normal. On round three, ask Claude whether the spec is the problem.

**Step 5.** Wait for the green CI tick on the PR page, then:
```bash
gh pr merge <N> --squash --delete-branch && git checkout main && git pull && uv run pytest
```
Then run that task's "Check it yourself" commands.

---

## Part 2: Task A, the exam runner (Codex → Claude → you)

**What it builds:**
- **`benchagent eval`** runs the AI over a set of scenarios. It opens each answer key only *after* the AI has
  answered, and a test proves that order.
- **The cache.** Each finished scenario is saved under a fingerprint of the exact setup: model (including the exact
  downloaded version), settings, prompt, tools, scenario. If you rerun the same command, it skips what's done.
  Runs where the model couldn't be reached (`llm_error`) aren't saved, so they're retried.
- **The report.** `runs.csv` has one row per scenario (opens in Numbers). `summary.md` has the metrics table.
- **`benchagent compare A B`** compares two runs scenario by scenario: which ones B fixed, which it broke, and whether
  the difference is bigger than chance (McNemar test).

**Codex prompt:**
```
Read AGENTS.md and docs/specs/week3.md. Do Task A only (decision D-015 in docs/decisions.md).
Create branch week3-task-a from an up-to-date main.
Before finishing, run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` and fix failures.
Then commit, push, and open a PR with `gh pr create`, titled "Week 3 Task A: eval runner + metrics".
In the PR description, list every file you changed and paste the summary of a 1-scenario smoke run.
Never modify src/benchagent/safety/, tests/safety/ or scenarios/generated/.
```
Codex may not be able to reach Ollama. If it can't do the smoke run, run the first command below yourself (on the
PR branch: `git checkout week3-task-a`) and paste the output into the PR as a comment.

**Check it yourself (after merging):**
```bash
uv run benchagent eval --config configs/ollama-qwen3-8b.toml --subset scenarios/dev-v1.txt --limit 1 --out /tmp/smoke
uv run benchagent eval --config configs/ollama-qwen3-8b.toml --subset scenarios/dev-v1.txt --limit 1 --out /tmp/smoke
cat /tmp/smoke/summary.md
```
- The first command takes about 2 minutes and prints a line like `[1/15] divider-000 correct 2 meas 120 s`.
- The second is instant and says `cached`. That's the cache working.
- `summary.md` starts with the date, git commit, config, model digest, **context length 16384**, prompt and tool set.

**If it goes wrong:**
- "Cannot reach the model server": the Ollama app isn't running. Open it and try again.
- `WARNING: Ollama context is 4096`: Part 1b didn't stick (maybe after a restart). Redo 1b.
- The second run isn't `cached`: paste both outputs into the review chat.

---

## Part 3: Task B, which model to develop with (Codex → Claude → you)

**What it builds:** a `think = false` setting that turns off qwen3's long "thinking out loud" before it answers, plus
two config files. Your `qwen3:4b` turned out to be a thinking-only model (Qwen3-4B-Thinking-2507), so its no-think
arm uses the separate `qwen3:4b-instruct` model instead (already pulled, 2026-11-19). If you ever reinstall:
`ollama pull qwen3:4b-instruct`.

**Codex prompt:**
```
Read AGENTS.md and docs/specs/week3.md. Do Task B only (decision D-015 in docs/decisions.md).
Create branch week3-task-b from an up-to-date main.
Before coding, re-run the one confirming curl against qwen3:8b from the spec, and put the command and result in the PR description.
Before finishing, run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` and fix failures.
Then commit, push, and open a PR with `gh pr create`, titled "Week 3 Task B: think flag + no-think presets".
Never modify src/benchagent/safety/, tests/safety/ or scenarios/generated/.
```

**Run the five arms (Tool: Terminal, about 4–5 hours, unattended).** An "arm" is one setup; each runs the 15 dev
scenarios. Paste all five lines at once; each starts when the previous one finishes.
```bash
caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-8b.toml --subset scenarios/dev-v1.txt --out docs/results/week3/dev-8b-think
caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-8b.toml --subset scenarios/dev-v1.txt --repeat 1 --out docs/results/week3/dev-8b-think-r1
caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-4b.toml --subset scenarios/dev-v1.txt --out docs/results/week3/dev-4b-think
caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-4b-instruct.toml --subset scenarios/dev-v1.txt --out docs/results/week3/dev-4b-instruct
caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-8b-nothink.toml --subset scenarios/dev-v1.txt --out docs/results/week3/dev-8b-nothink
```

| Arm | Model | Thinking | Compared with |
|---|---|---|---|
| B1 `dev-8b-think` | 8b | on | the reference |
| B1-r1 `dev-8b-think-r1` | 8b | on, run again | B1: noise floor |
| B2 `dev-4b-think` | 4b | on | B1: model size |
| B3 `dev-4b-instruct` | 4b-instruct | none (instruct model) | B2: thinking vs instruct |
| B4 `dev-8b-nothink` | 8b | off | B1: thinking |

If one stops partway, run the same line again; it continues from the cache. Leave the laptop alone meanwhile.

**Pick the winner (Tool: Claude, new chat):**
```
Task B runs are done. Read D-015 and every docs/results/week3/dev-*/summary.md and runs.csv.
Part 1c 4b re-check at 16k context: <paste your 3 results>.
Apply the D-015 rule, use B1 vs B1-r1 as the noise floor, fill in D-015's outcome, record the 1c results, and update STATUS.md.
```
The winner becomes your quick-check model for Week 4. Task C's big runs stay on 8b with thinking either way, so its
results stay comparable.

---

## Part 4: Task C, scope and current meter (Codex → Claude → you)

**What it builds:**
- **Two new tools.** `capture_waveform` is the scope: "what does this node's voltage do right after power-on?". It
  returns 21 time points, so a long capture can't flood the AI. `measure_current` is the current meter. Helper parts
  and the op-amp block (`X1`) stay hidden.
- **Three tool sets.** `dc` (voltages only, as now), `scope` (+ waveform), `full` (+ current). On your real boards a
  scope probe is as easy as a multimeter probe, but measuring current means cutting into the circuit. So `scope` is
  the result that carries over to the real bench.
- **Prompt v2:** "take measurements with the tools" instead of "measure node voltages". Used by all three arms.
- **A "could these tools see it?" check.** Answering "no fault" counts as correct only if the fault really was
  invisible to that tool set. Lookalike faults are worked out per tool set too.
- **Baselines with the same tools,** so the AI isn't only compared against a program that can't see capacitors.

**Codex prompt:**
```
Read AGENTS.md and docs/specs/week3.md. Do Task C only (decision D-016 in docs/decisions.md).
Create branch week3-task-c from an up-to-date main.
Before finishing, run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` and fix failures.
Then commit, push, and open a PR with `gh pr create`, titled "Week 3 Task C: scope + current tools".
In the PR description, list every file you changed, include the per-scenario visibility table (dc_visible, visible with scope, visible with full) and the scope and full baseline summaries.
Never modify src/benchagent/safety/, tests/safety/ or scenarios/generated/.
```

**Check it yourself (after merging):**
```bash
uv run benchagent baseline --tools dc --out /tmp/base-dc
diff <(cut -d, -f1-9 /tmp/base-dc/baseline.csv) <(cut -d, -f1-9 docs/results/week2/baseline.csv) && echo SAME
uv run benchagent baseline --tools scope --out docs/results/week3/baseline-scope
uv run benchagent baseline --tools full --out docs/results/week3/baseline-full
echo rc_filter-008 > /tmp/one.txt
uv run benchagent eval --config configs/ollama-qwen3-8b.toml --subset /tmp/one.txt --prompt v2 --tools scope --out /tmp/c-smoke
```
- `SAME` means the DC baseline still gives exactly the Week 2 answers.
- The scope/full baselines should find some of the 7 hidden faults, with many more measurements than 192. Some may
  stay hidden (e.g. the regulator's capacitor charges almost instantly at power-on). That's a finding, not a bug.
- `rc_filter-008` is an open capacitor. Ask Claude to open its trace and say whether the AI used `capture_waveform`.

**Overnight runs (one per night; all 60 scenarios, 8b with thinking, prompt v2):**
```bash
caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-8b.toml --prompt v2 --tools dc --out docs/results/week3/full60-8b-v2-dc
```
```bash
caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-8b.toml --prompt v2 --tools scope --out docs/results/week3/full60-8b-v2-scope
```
```bash
caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-8b.toml --prompt v2 --tools full --out docs/results/week3/full60-8b-v2-full
```
Each takes 2–7 hours. If one stops partway, run the same line again; it continues from the cache.

---

## Part 5: Wrap up the week (Tool: Terminal, then Claude, 30 minutes)

**5a. Save the results:**
```bash
git checkout main && git pull
git checkout -b week3-results
git add docs/results/week3
git commit -m "Week 3: eval results"
git push -u origin week3-results
gh pr create --fill
```
Wait for the green tick, then:
```bash
gh pr merge --squash --delete-branch
git checkout main && git pull
```
Only `runs.csv` and `summary.md` files go in git. Traces stay in `traces/`, which git ignores.

**5b. Write-up (Claude, new chat):**
```
Week 3 runs are done. Read STATUS.md, D-015, D-016 and every docs/results/week3/*/ folder.
Write docs/results/week3/README.md: paired comparisons with `benchagent compare` (C0 vs C1, C1 vs C2; which scenarios each change fixed or broke, checked against the B1 vs B1-r1 noise floor), results by tool set, and measurements against both baselines.
Update STATUS.md and tell me what to decide before Week 4.
```

**Week 3 is done when all of these are true:**
- [ ] Ollama context is 16384 and shows in every `summary.md`.
- [ ] Tasks A, B and C are merged, and CI is green on `main`.
- [ ] The five dev arms, the three full-60 arms and both new baselines are in `docs/results/week3/`.
- [ ] D-015's outcome is filled in.
- [ ] `docs/results/week3/README.md` is written and `STATUS.md` is updated.
- [ ] Nothing protected changed. This should print nothing:
  ```bash
  git log --oneline --since=2026-11-19 -- src/benchagent/safety tests/safety scenarios/generated
  ```

---

## Glossary (new words this week)
- **Arm:** one setup in an experiment (e.g. "8b, thinking on, DC tools").
- **Cache / fingerprint:** saved results keyed by everything that defines a setup; change any part and it runs again.
- **Context window:** how much text the model can see at once; past it, the start of the conversation is forgotten.
- **Dev subset:** the 15 practice scenarios, for quick checks only.
- **Exact accuracy:** named the actually injected fault. **Scored accuracy:** also accepts lookalikes (D-014).
- **Tool-call rate:** share of runs where the AI used at least one real tool.
- **Noise floor:** how many answers change when you simply run the same setup twice.
- **Paired comparison:** comparing two arms scenario by scenario ("fixed 6, broke 1"), not just their totals.
- **McNemar test:** checks whether a "fixed vs broke" difference is bigger than chance.
- **Wilson interval:** the honest error bar on an accuracy figure from a small exam.
- **Model digest:** the ID of the exact downloaded model; it changes if `ollama pull` fetches a new version.
- **Thermal throttling:** the fanless Mac slowing itself down when hot, which makes later runs look slower.
