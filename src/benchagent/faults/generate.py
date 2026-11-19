"""Seeded, stratified scenario generation with DC equivalence ground truth."""

import json
import logging
import random
from dataclasses import asdict
from pathlib import Path
from typing import Any

from benchagent.circuits import list_circuits, load_circuit
from benchagent.faults import Fault, catalog, inject, simulate_probes
from benchagent.instruments.ngspice import NgspiceError

GENERATOR_VERSION = 1
logger = logging.getLogger(__name__)


def probes_match(actual: dict[str, float], expected: dict[str, float]) -> bool:
    """Compare DC probes using 10 mV or 1% of the reference, whichever is larger."""
    return all(
        abs(actual[node] - value) <= max(0.01, abs(value) * 0.01)
        for node, value in expected.items()
    )


def _rounded(value: Any) -> Any:
    if isinstance(value, float):
        return float(f"{value:.4g}")
    if isinstance(value, dict):
        return {key: _rounded(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_rounded(item) for item in value]
    return value


def _write_json(path: Path, data: dict) -> None:
    path.write_text(
        json.dumps(_rounded(data), sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def generate(seed: int, per_circuit: int, out_dir: Path) -> list[Path]:
    """Simulate each candidate once, sample without replacement, and write scenarios.

    The complete fault dictionary is held in memory for this invocation. Sampling
    cycles over fault types, dropping exhausted types; requests beyond the viable
    catalog are rejected rather than silently duplicating scenarios. The selected
    scenarios are shuffled before numbering so IDs do not encode fault types.
    """
    if per_circuit < 1:
        raise ValueError("per_circuit must be at least 1")
    rng = random.Random(seed)
    records = []
    paths = []
    failures = []
    for name in sorted(list_circuits()):
        circuit = load_circuit(name)
        reference = simulate_probes(circuit.netlist, circuit)
        dictionary = []
        for fault in catalog(circuit):
            try:
                volts = simulate_probes(inject(circuit.netlist, fault), circuit)
            except NgspiceError as exc:
                logger.warning("Catalog simulation failed: %s %s: %s", name, fault, exc)
                # Diagnostics can contain temporary paths; keep them in logs only.
                failures.append({"circuit": name, "fault": asdict(fault)})
            else:
                dictionary.append((fault, volts))
        if per_circuit - 1 > len(dictionary):
            raise ValueError(
                f"{name}: requested {per_circuit - 1} faults; only {len(dictionary)} viable"
            )
        groups = {}
        for fault, volts in dictionary:
            groups.setdefault(fault.type, []).append((fault, volts))
        for group in groups.values():
            rng.shuffle(group)
        selected = [(Fault("none", "", {}), reference)]
        while len(selected) < per_circuit:
            for kind in sorted(groups):
                if groups[kind] and len(selected) < per_circuit:
                    selected.append(groups[kind].pop())
        rng.shuffle(selected)
        for number, (fault, volts) in enumerate(selected):
            scenario_id = f"{name}-{number:03d}"
            directory = out_dir / scenario_id
            directory.mkdir(parents=True, exist_ok=True)
            visible = not probes_match(volts, reference)
            truth = {
                "scenario_id": scenario_id,
                "circuit": name,
                "seed": seed,
                "generator_version": GENERATOR_VERSION,
                "fault": asdict(fault),
                "expected": reference,
                "dut": volts,
                "max_abs_delta_v": max(abs(volts[node] - reference[node]) for node in reference),
                "dc_visible": visible,
                "indistinguishable_from": [
                    asdict(other)
                    for other, candidate in dictionary
                    if other != fault and probes_match(volts, candidate)
                ],
            }
            (directory / "dut.cir").write_text(inject(circuit.netlist, fault), encoding="utf-8")
            _write_json(directory / "truth.json", truth)
            paths.append(directory)
            records.append(
                {
                    "scenario_id": scenario_id,
                    "type": fault.type,
                    "component": fault.component,
                    "dc_visible": visible,
                }
            )
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_json(
        out_dir / "index.json",
        {
            "seed": seed,
            "generator_version": GENERATOR_VERSION,
            "scenarios": records,
            "failed_catalog_faults": failures,
        },
    )
    return paths
