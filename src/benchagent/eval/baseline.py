"""Fault-dictionary DC baseline; no scenario paths or answer keys are inputs."""

import logging
from functools import cache

from benchagent.circuits import load_circuit
from benchagent.faults import Fault, catalog, inject, simulate_probes
from benchagent.faults.generate import probes_match
from benchagent.instruments.ngspice import NgspiceError
from benchagent.instruments.sim import exposed_elements, sim_bench

logger = logging.getLogger(__name__)


@cache
def _dictionary(circuit_name: str) -> tuple[tuple[Fault, dict[str, float]], ...]:
    circuit = load_circuit(circuit_name)
    entries = []
    for fault in catalog(circuit):
        try:
            volts = simulate_probes(inject(circuit.netlist, fault), circuit)
        except NgspiceError as exc:
            logger.warning("Catalog simulation failed: %s %s: %s", circuit_name, fault, exc)
        else:
            entries.append((fault, volts))
    return tuple(entries)


def diagnose(circuit_name: str, dut_netlist: str, tool_set: str = "dc") -> dict:
    """Measure every accessible probe and match a cached reference fault catalog.

    Normalized squared distance uses candidate voltages, with catalog order
    breaking ties. Counts include DUT probes only, not dictionary construction.
    """
    if tool_set != "dc":
        return _diagnose_tools(circuit_name, dut_netlist, tool_set)
    circuit = load_circuit(circuit_name)
    dictionary = _dictionary(circuit_name)
    bench = sim_bench(
        dut_netlist,
        probe_nodes=circuit.probe_nodes,
        probe_elements=exposed_elements(circuit.netlist),
        supply=circuit.supply,
    )
    measured = {node: bench.meter.measure_voltage(node) for node in circuit.probe_nodes}
    if probes_match(measured, circuit.expected):
        fault = Fault("none", "", {})
        explanation = "All DC probes match expected voltages within tolerance."
    else:
        if not dictionary:
            raise ValueError(f"No viable catalog faults for {circuit_name}")
        fault, _ = min(
            dictionary,
            key=lambda entry: sum(
                ((measured[node] - value) / max(abs(value), 0.1)) ** 2
                for node, value in entry[1].items()
            ),
        )
        explanation = "Closest catalog fault by normalized squared DC voltage distance."
    return {
        "fault_type": fault.type,
        "component": fault.component,
        "explanation": explanation,
        "measurements": len(measured),
    }


def _diagnose_tools(circuit_name: str, dut_netlist: str, tool_set: str) -> dict:
    from benchagent.eval.visibility import (
        dictionary,
        measurement_count,
        observe,
        reference,
        signatures_match,
    )

    circuit = load_circuit(circuit_name)
    measured = observe(dut_netlist, circuit, tool_set)
    if signatures_match(measured, reference(circuit_name, tool_set)):
        fault = Fault("none", "", {})
    else:
        entries = dictionary(circuit_name, tool_set)
        if not entries:
            raise ValueError(f"No viable catalog faults for {circuit_name}")
        fault, _ = min(
            entries,
            key=lambda entry: sum(
                ((measured[key] - value) / max(abs(value), 1e-6 if key.startswith("i:") else 0.1))
                ** 2
                for key, value in entry[1].items()
            ),
        )
    return {
        "fault_type": fault.type,
        "component": fault.component,
        "explanation": "Closest tool-matched catalog signature, with healthy tolerance check.",
        "measurements": measurement_count(circuit, tool_set),
    }
