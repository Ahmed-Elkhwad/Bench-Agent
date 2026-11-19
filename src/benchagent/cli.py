"""Command-line entry point for a simulated diagnosis."""

import argparse
import json
import shutil
from collections import Counter
from pathlib import Path

from benchagent.agent.loop import run_agent
from benchagent.circuits import load_circuit
from benchagent.config import load_config
from benchagent.faults.generate import generate
from benchagent.instruments.sim import sim_bench
from benchagent.llm.openai_compat import OpenAICompatBackend


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="benchagent")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Diagnose a simulated circuit")
    run.add_argument("--config", type=Path, required=True)
    run.add_argument("--circuit", required=True)
    run.add_argument("--dut", type=Path, required=True)
    run.add_argument("--out", type=Path, default=Path("traces"))
    gen = commands.add_parser("gen-scenarios", help="Generate seeded single-fault scenarios")
    gen.add_argument("--seed", type=int, required=True)
    gen.add_argument("--per-circuit", type=int, default=12)
    gen.add_argument("--out", type=Path, required=True)
    gen.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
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
    try:
        config = load_config(args.config)
        circuit = load_circuit(args.circuit)
        bench = sim_bench(
            args.dut.read_text(encoding="utf-8"),
            probe_nodes=circuit.probe_nodes,
            supply=circuit.supply,
        )
        trace = run_agent(
            OpenAICompatBackend(config),
            bench,
            circuit.netlist,
            config,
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
    return 0 if trace.status == "diagnosed" else 1
