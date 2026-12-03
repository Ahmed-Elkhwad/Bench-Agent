"""Runtime, tool-matched observations; the frozen scenario truth is never rewritten."""

import hashlib
import json
import logging
import os
from dataclasses import asdict
from functools import cache
from pathlib import Path

from benchagent.agent.tools import tools_for
from benchagent.circuits import CircuitInfo, load_circuit
from benchagent.faults import Fault, catalog, inject, simulate_probes
from benchagent.instruments.ngspice import NgspiceError
from benchagent.instruments.sim import exposed_elements, sim_bench
from benchagent.instruments.waveform import resample

T_STOP = 0.01
T_STEP = 0.00001
VISIBILITY_VERSION = 1
logger = logging.getLogger(__name__)


def observe(netlist: str, circuit: CircuitInfo, tool_set: str) -> dict[str, float]:
    """Flatten voltages, resampled waveforms and currents into one signature."""
    tools_for(tool_set)
    signature = {f"v:{node}": value for node, value in simulate_probes(netlist, circuit).items()}
    if tool_set == "dc":
        return signature
    bench = sim_bench(
        netlist,
        probe_nodes=circuit.probe_nodes,
        probe_elements=exposed_elements(circuit.netlist),
        supply=circuit.supply,
    )
    for node in circuit.probe_nodes:
        points = resample(bench.scope.capture_waveform(node, T_STOP, T_STEP), T_STOP)
        signature.update({f"w:{node}:{i}": v for i, (_, v) in enumerate(points)})
    if tool_set == "full":
        signature.update(
            {
                f"i:{element}": bench.meter.measure_current(element)
                for element in exposed_elements(circuit.netlist)
            }
        )
    return signature


def signatures_match(actual: dict[str, float], candidate: dict[str, float]) -> bool:
    """Directional generator tolerance: candidate sets the relative scale."""
    return actual.keys() == candidate.keys() and all(
        abs(actual[key] - value) <= max(1e-6 if key.startswith("i:") else 0.01, abs(value) * 0.01)
        for key, value in candidate.items()
    )


@cache
def dictionary(circuit_name: str, tool_set: str) -> tuple[tuple[Fault, dict[str, float]], ...]:
    circuit = load_circuit(circuit_name)
    entries = []
    for fault in catalog(circuit):
        try:
            signature = observe(inject(circuit.netlist, fault), circuit, tool_set)
        except NgspiceError as exc:
            logger.warning("Catalog simulation failed: %s %s: %s", circuit_name, fault, exc)
        else:
            entries.append((fault, signature))
    return tuple(entries)


@cache
def reference(circuit_name: str, tool_set: str) -> dict[str, float]:
    circuit = load_circuit(circuit_name)
    return observe(circuit.netlist, circuit, tool_set)


def visibility(
    truth: dict, dut_netlist: str, tool_set: str, cache_dir: Path = Path("traces/cache/visibility")
) -> dict:
    """Cache visibility and equivalents by content, scenario, tool set and window."""
    tools_for(tool_set)
    circuit = load_circuit(truth["circuit"])
    inputs = {
        "circuit": asdict(circuit),
        "dut": dut_netlist,
        "fault": truth["fault"],
        "scenario": truth.get("scenario_id"),
        "tools": tool_set,
        "window": [T_STOP, T_STEP],
        "version": VISIBILITY_VERSION,
    }
    key = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    path = Path(cache_dir) / f"{key}.json"
    if path.is_file():
        return json.loads(path.read_text())
    measured = observe(dut_netlist, circuit, tool_set)
    result = {
        "visible": not signatures_match(measured, reference(circuit.name, tool_set)),
        "equivalents": [
            asdict(fault)
            for fault, candidate in dictionary(circuit.name, tool_set)
            if asdict(fault) != truth["fault"] and signatures_match(measured, candidate)
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    os.replace(temporary, path)
    return result


def visible(truth: dict, dut_netlist: str, tool_set: str) -> bool:
    return visibility(truth, dut_netlist, tool_set)["visible"]


def equivalents(truth: dict, dut_netlist: str, tool_set: str) -> list[dict]:
    return visibility(truth, dut_netlist, tool_set)["equivalents"]


def measurement_count(circuit: CircuitInfo, tool_set: str) -> int:
    tools_for(tool_set)
    return len(circuit.probe_nodes) * (1 if tool_set == "dc" else 2) + (
        len(exposed_elements(circuit.netlist)) if tool_set == "full" else 0
    )
