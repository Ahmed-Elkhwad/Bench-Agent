"""Command-line entry point for a simulated diagnosis."""

import argparse
import csv
import json
import shutil
from collections import Counter
from pathlib import Path
from time import perf_counter

from benchagent.agent.loop import run_agent
from benchagent.circuits import load_circuit
from benchagent.config import load_config
from benchagent.eval.baseline import diagnose
from benchagent.eval.report import compare, read_rows
from benchagent.eval.runner import run_eval
from benchagent.eval.scenarios import load_scenario_ids, scenario_circuit
from benchagent.eval.scoring import exact_match, score, score_tool_aware
from benchagent.eval.visibility import visibility
from benchagent.faults.generate import generate
from benchagent.instruments.sim import exposed_elements, sim_bench
from benchagent.llm.openai_compat import OpenAICompatBackend


def _baseline(scenarios: Path, out: Path, tool_set: str = "dc") -> None:
    started = perf_counter()
    paths = sorted(path for path in scenarios.iterdir() if path.is_dir())
    if not paths:
        raise ValueError("No scenario directories found")
    rows = []
    for path in paths:
        circuit = scenario_circuit(path.name)
        run_started = perf_counter()
        dut = (path / "dut.cir").read_text(encoding="utf-8")
        prediction = diagnose(circuit, dut, tool_set)
        wall_s = perf_counter() - run_started
        truth = json.loads((path / "truth.json").read_text(encoding="utf-8"))
        view = visibility(truth, dut, tool_set)
        rows.append(
            dict(
                scenario_id=path.name,
                circuit=circuit,
                true_type=truth["fault"]["type"],
                true_component=truth["fault"]["component"],
                predicted_type=prediction["fault_type"],
                predicted_component=prediction["component"],
                correct=score(prediction, truth),
                measurements=prediction["measurements"],
                dc_visible=truth["dc_visible"],
                wall_s=wall_s,
                exact=exact_match(prediction, truth),
                correct_tool_aware=score_tool_aware(prediction, truth, tool_set, **view),
            )
        )
    out.mkdir(parents=True, exist_ok=True)
    with (out / "baseline.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    groups = {"Overall": rows}
    for column in ("circuit", "true_type"):
        for value in sorted({row[column] for row in rows}):
            groups[f"{column}: {value}"] = [row for row in rows if row[column] == value]
    groups["DC-visible"] = [row for row in rows if row["dc_visible"]]
    groups["Non-DC-visible"] = [row for row in rows if not row["dc_visible"]]
    summary = [
        f"# Baseline summary: {tool_set}",
        "",
        "| Group | n | Scored | Tool-aware | Exact | Mean measurements |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for label, group in groups.items():
        correct = sum(row["correct"] for row in group)
        accuracy = f"{correct / len(group):.1%}" if group else "n/a"
        print(f"{label}: {correct}/{len(group)} ({accuracy})")
        scores = [
            f"{sum(row[key] for row in group)}/{len(group)}"
            for key in ("correct", "correct_tool_aware", "exact")
        ]
        measurements = sum(row["measurements"] for row in group) / len(group) if group else 0
        summary.append(
            f"| {label} | {len(group)} | " + " | ".join(scores) + f" | {measurements:.4g} |"
        )
    (out / "summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(f"Total baseline wall time: {perf_counter() - started:.3f} s")
    print(f"CSV: {out / 'baseline.csv'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="benchagent")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Diagnose a simulated circuit")
    run.add_argument("--config", type=Path, required=True)
    run.add_argument("--circuit")
    run.add_argument("--tools", choices=["dc", "scope", "full"], default="dc")
    run.add_argument("--prompt", default="v1")
    run.add_argument("--dut", type=Path)
    run.add_argument("--scenario", type=Path)
    run.add_argument("--out", type=Path, default=Path("traces"))
    gen = commands.add_parser("gen-scenarios", help="Generate seeded single-fault scenarios")
    gen.add_argument("--seed", type=int, required=True)
    gen.add_argument("--per-circuit", type=int, default=12)
    gen.add_argument("--out", type=Path, required=True)
    gen.add_argument("--force", action="store_true")
    baseline = commands.add_parser("baseline", help="Score the fault-dictionary baseline")
    baseline.add_argument("--tools", choices=["dc", "scope", "full"], default="dc")
    baseline.add_argument("--scenarios", type=Path, default=Path("scenarios/generated"))
    baseline.add_argument("--out", type=Path, default=Path("docs/results/week2"))
    evaluation = commands.add_parser("eval", help="Run a resumable scenario evaluation")
    evaluation.add_argument("--config", type=Path, required=True)
    evaluation.add_argument("--scenarios", type=Path, default=Path("scenarios/generated"))
    evaluation.add_argument("--subset", type=Path)
    evaluation.add_argument("--prompt", default="v1")
    evaluation.add_argument("--tools", choices=["dc", "scope", "full"], default="dc")
    evaluation.add_argument("--repeat", type=int, default=0)
    evaluation.add_argument("--limit", type=int)
    evaluation.add_argument("--rerun", action="store_true")
    evaluation.add_argument("--out", type=Path, required=True)
    comparison = commands.add_parser("compare", help="Compare paired evaluation results")
    comparison.add_argument("arm_a", type=Path)
    comparison.add_argument("arm_b", type=Path)
    comparison.add_argument(
        "--metric", choices=["correct", "exact", "correct_tool_aware"], default="exact"
    )
    args = parser.parse_args(argv)
    if args.command in ("eval", "compare"):
        try:
            if args.command == "compare":
                result = compare(
                    read_rows(args.arm_a / "runs.csv"),
                    read_rows(args.arm_b / "runs.csv"),
                    args.metric,
                )
                print(json.dumps(result, indent=2))
                return 0
            ids = load_scenario_ids(args.scenarios, args.subset)
            rows = run_eval(
                load_config(args.config),
                args.scenarios,
                ids,
                args.prompt,
                args.tools,
                args.out,
                Path("traces/cache"),
                OpenAICompatBackend,
                repeat=args.repeat,
                rerun=args.rerun,
                limit=args.limit,
                subset_path=args.subset,
            )
            return 0 if len(rows) == len(ids) else 1
        except (OSError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))
    if args.command == "baseline":
        try:
            _baseline(args.scenarios, args.out, args.tools)
        except (OSError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))
        return 0
    if args.command == "gen-scenarios":
        if args.per_circuit < 1:
            parser.error("--per-circuit must be at least 1")
        if args.out.exists() and (not args.out.is_dir() or any(args.out.iterdir())):
            if not args.force:
                parser.error("Output is non-empty; pass --force to overwrite")
            if not args.out.is_dir() or args.out.is_symlink():
                parser.error("Output must be a directory, not a file or symlink")
            shutil.rmtree(args.out)
        try:
            paths = generate(args.seed, args.per_circuit, args.out)
        except (OSError, ValueError, RuntimeError) as exc:
            parser.error(str(exc))
        kinds = ("none", "open", "short", "wrong_value", "swapped")
        print(f"{'circuit':<16}" + "".join(f"{kind:>13}" for kind in kinds) + f"{'dc_visible':>13}")
        counts = {}
        for path in paths:
            truth = json.loads((path / "truth.json").read_text(encoding="utf-8"))
            row = counts.setdefault(truth["circuit"], Counter())
            row[truth["fault"]["type"]] += 1
            row["dc_visible"] += truth["dc_visible"]
        for name, row in sorted(counts.items()):
            print(f"{name:<16}" + "".join(f"{row[kind]:>13}" for kind in (*kinds, "dc_visible")))
        visible = sum(row["dc_visible"] for row in counts.values())
        print(
            f"Total: {len(paths)} scenarios; {visible} DC-visible; "
            f"{len(paths) - visible} non-DC-visible"
        )
        index = json.loads((args.out / "index.json").read_text(encoding="utf-8"))
        print(f"Catalog simulation failures: {len(index['failed_catalog_faults'])}")
        return 0
    if args.scenario is not None:
        if args.circuit is not None or args.dut is not None:
            parser.error("--scenario and --circuit/--dut are mutually exclusive")
    elif args.circuit is None or args.dut is None:
        parser.error("Provide either --scenario or both --circuit and --dut")
    try:
        if args.scenario is not None:
            args.circuit = scenario_circuit(args.scenario.name)
            args.dut = args.scenario / "dut.cir"
        config = load_config(args.config)
        circuit = load_circuit(args.circuit)
        bench = sim_bench(
            args.dut.read_text(encoding="utf-8"),
            probe_nodes=circuit.probe_nodes,
            probe_elements=exposed_elements(circuit.netlist),
            supply=circuit.supply,
        )
        trace = run_agent(
            OpenAICompatBackend(config),
            bench,
            circuit.netlist,
            config,
            args.prompt,
            tool_set=args.tools,
            dut_path=args.dut,
            out_dir=args.out,
        )
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    totals = trace.totals
    print(f"Status: {trace.status}")
    print(f"Diagnosis: {json.dumps(trace.diagnosis, ensure_ascii=False)}")
    print(f"Steps: {totals['steps']} | Measurements: {totals['measurements']}")
    print(f"Tokens: {totals['prompt_tokens']} prompt, {totals['completion_tokens']} completion")
    print(f"Time: {totals['wall_s']:.2f} s")
    print(f"Trace: {trace.trace_path}")
    if args.scenario is not None:
        try:
            truth = json.loads((args.scenario / "truth.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
        print(f"Ground truth: {json.dumps(truth['fault'], ensure_ascii=False)}")
        print(f"Correct: {'yes' if score(trace.diagnosis, truth) else 'no'}")
    return 0 if trace.status == "diagnosed" else 1
