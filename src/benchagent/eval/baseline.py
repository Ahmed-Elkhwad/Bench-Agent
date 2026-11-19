"""Fault-dictionary DC baseline; no scenario paths or answer keys are inputs."""

import logging
from functools import cache

from benchagent.circuits import load_circuit
from benchagent.faults import Fault, catalog, inject, simulate_probes
from benchagent.faults.generate import probes_match
from benchagent.instruments.ngspice import NgspiceError
from benchagent.instruments.sim import sim_bench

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


def diagnose(circuit_name: str, dut_netlist: str) -> dict:
    """Measure every accessible probe and match a cached reference fault catalog.

    Normalized squared distance uses candidate voltages, with catalog order
    breaking ties. Counts include DUT probes only, not dictionary construction.
    """
    circuit = load_circuit(circuit_name)
    dictionary = _dictionary(circuit_name)
    bench = sim_bench(dut_netlist, probe_nodes=circuit.probe_nodes, supply=circuit.supply)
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
