"""Command-line entry point for a simulated diagnosis."""

import argparse
import json
from pathlib import Path

from benchagent.agent.loop import run_agent
from benchagent.circuits import load_circuit
from benchagent.config import load_config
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
    args = parser.parse_args(argv)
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
