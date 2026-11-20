# Week 3 guide, step by step

**Week 3 goal:** have the AI take the whole exam automatically, grade it with fair metrics, and run two clean
experiments: (1) which model to use while developing, and (2) whether giving the AI a current meter and a
scope helps.

The technical spec Codex works from is `docs/specs/week3.md`. The decisions behind it are D-015 and D-016 in
`docs/decisions.md`. The task loop (Codex → PR → Claude review → merge → check it yourself) is the same as in
Week 2; see "How every task works" in `docs/week2-guide.md`. Use `week3-task-<x>` for branch names.

Time: about 6–8 hours of your time, plus **two overnight runs** (Part 4). The laptop does the waiting.

---

## Part 0: Why this week looks like this (read once, 10 minutes)

- **The baseline scored 60/60.** So "accuracy" can't show the AI is better. We compare three things instead:
  - **exact accuracy**: did it name the *actual* injected fault, not just a lookalike?
  - **measurements**: did it need fewer measurements than the baseline (which always measures every node)?
  - **tool-call rate**: did it actually use the tools? In Week 2 Part 7, 2 of 3 runs with the 4b model never did.
- **One full exam with 8b takes 2–5 hours.** That's why Task A caches every finished scenario: if the laptop sleeps
  or you press Ctrl-C, rerunning the same command continues where it stopped.
- **The dev subset** (`scenarios/dev-v1.txt`, 15 scenarios) is for quick checks, about 1 hour with 8b. It was chosen
  by hand after seeing results, so it's like practice questions: fine for deciding what to try, not for final claims.
  Final claims always use all 60.
- **One variable at a time.** Task B changes only the model or the thinking setting. Task C changes only the tools.
  That's why Task C uses a new prompt (v2) in *both* arms: the old prompt says "measure node voltages", which would
  push the AI away from the new tools in one arm only.

---

## Part 1: Get ready (Tool: Terminal, 5 minutes)
```bash
cd ~/"AI bench debugging agent"
git checkout main && git pull
uv sync --extra dev
uv run pytest
ollama list        # qwen3:4b and qwen3:8b should be listed
```
Before an overnight run, plug in the charger and stop the Mac from sleeping:
`caffeinate -i <command>` keeps it awake for as long as `<command>` runs.

---

## Part 2: Accept D-016 (Tool: Claude, 10 minutes)

D-015 is already accepted (from your answers when we planned the week). D-016 is **proposed**. Read it, then in a
Claude chat say "accept D-016" or tell me what to change. The main points in plain words:
- The AI gets two new tools: a current meter and a scope ("what happens to this node's voltage when the power
  turns on").
- Scope results are shrunk to 21 points so they don't overwhelm the AI.
- Grading changes a bit: if the scope *could* have seen a fault, answering "no fault" no longer counts as correct.
- The baseline also gets the new tools, so the comparison stays fair.

---

## Part 3: Task A, the exam runner (Codex → Claude → you)

**What it builds:** `benchagent eval`, which runs the AI over many scenarios, saves a cached result per scenario,
and writes `runs.csv` (one row per scenario, opens in Numbers) + `summary.md` (the metrics table).

**Codex prompt:**
```
Read AGENTS.md and docs/specs/week3.md. Do Task A only (decision D-015 in docs/decisions.md).
Create branch week3-task-a from an up-to-date main.
Before finishing, run `uv run pytest`, `uv run ruff check .` and `uv run ruff format --check .` and fix failures.
Then commit, push, and open a PR with `gh pr create`, titled "Week 3 Task A: eval runner + metrics".
In the PR description, list every file you changed and paste the summary of a 1-scenario smoke run.
Never modify src/benchagent/safety/, tests/safety/ or scenarios/generated/.
```
Codex can't reach Ollama from CI. If it can't run the smoke test itself, you run the "check it yourself" command
below and paste the output into the PR.

**Check it yourself (after merging):**
```bash
uv run benchagent eval --config configs/ollama-qwen3-8b.toml --subset scenarios/dev-v1.txt --limit 1 --out /tmp/smoke
uv run benchagent eval --config configs/ollama-qwen3-8b.toml --subset scenarios/dev-v1.txt --limit 1 --out /tmp/smoke
```
The first command takes about 2 minutes. The second should be instant and say `cached` for `divider-000`.

---

## Part 4a: Task B, which model to develop with (Codex → Claude → you)

**What it builds:** a `think = false` setting (turns off qwen3's long "thinking" before it answers) and two new
config files. Codex first checks with `curl` which setting Ollama actually honours.

**Codex prompt:** same pattern, with `Task B`, `week3-task-b`, title "Week 3 Task B: think flag + no-think presets".
Codex will ask to run `curl` against `localhost:11434` (your local Ollama). Approve that, and deny any other
network command.

**Run the four arms (Tool: Terminal, about 2–3 hours in total; can run unattended):**
```bash
for arm in 8b 4b 4b-nothink 8b-nothink; do
  name=$(echo $arm | sed 's/^\(..\)$/\1-think/')
  caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-$arm.toml \
    --subset scenarios/dev-v1.txt --out docs/results/week3/dev-$name
done
```
Then ask Claude: "Task B runs are done. Read the four `docs/results/week3/dev-*/summary.md`, apply the D-015 rule,
and fill in the outcome." Whatever wins becomes your quick-check model. Task C's overnight runs stay on 8b-think.

---

## Part 4b: Task C, current meter + scope (Codex → Claude → you)

**What it builds:** tool set `full`, prompt v2, a "could the tools have seen this fault?" check, tool-aware grading
and a full-tools baseline.

**Codex prompt:** same pattern, with `Task C`, `week3-task-c`, title "Week 3 Task C: current + waveform tools".
Add: "In the PR description, include the per-scenario visibility table (dc_visible vs visible with full tools) and the
full-baseline summary."

**Overnight runs (one per night, or both back to back on a weekend):**
```bash
caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-8b.toml --prompt v2 --tools dc   --out docs/results/week3/full60-8b-v2-dc
caffeinate -i uv run benchagent eval --config configs/ollama-qwen3-8b.toml --prompt v2 --tools full --out docs/results/week3/full60-8b-v2-full
```
If one stops partway, run the same line again; it continues from the cache.

---

## Part 5: Wrap up the week (Tool: Claude, 20 minutes)
```bash
git checkout -b week3-results
git add docs/results/week3
git commit -m "Week 3: eval results"
git push -u origin week3-results && gh pr create --fill
```
Then in a new Claude chat: "Week 3 runs are done. Read STATUS.md, D-015, D-016 and every `docs/results/week3/*/`
folder. Write `docs/results/week3/README.md` (paired comparisons, which scenarios each change fixed or broke), update
STATUS.md, and tell me what to decide before Week 4."

**Week 3 is done when all of these are true:**
- [ ] Tasks A–C are merged and CI is green.
- [ ] The four dev arms + two full-60 arms + the full baseline are in `docs/results/week3/`.
- [ ] D-015's outcome is filled in and D-016 is accepted.
- [ ] `git log --oneline -- src/benchagent/safety tests/safety scenarios/generated` shows nothing new this week.

---

## Glossary (new words this week)
- **Arm:** one setup in an experiment (e.g. "8b, thinking on, DC tools").
- **Cache:** saved results keyed by the exact setup; same setup + same scenario = skip and reuse.
- **Paired comparison:** compare two arms scenario by scenario ("fixed 6, broke 1"), not just their totals. That's
  more reliable on a small exam.
- **Tool-call rate:** share of runs where the AI used at least one real tool.
- **Wilson interval:** the honest error bar on an accuracy figure from a small sample.
