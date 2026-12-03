"""Baseline measures DUT probes and independently simulates a cached dictionary."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from benchagent.circuits import list_circuits, load_circuit
from benchagent.eval import baseline
from benchagent.eval.scoring import score
from benchagent.faults import Fault, inject
from benchagent.instruments.ngspice import NgspiceError


@pytest.mark.ngspice
def test_divider_wrong_value():
    circuit = load_circuit("divider")
    dut = inject(circuit.netlist, Fault("wrong_value", "R2", {"to": "1k"}))
    diagnosis = baseline.diagnose("divider", dut)
    assert diagnosis["fault_type"] == "wrong_value"
    # R1 x10 and R2 x0.1 have identical DC voltages. Catalog order picks R1.
    assert score(
        diagnosis,
        {
            "circuit": "divider",
            "fault": {"type": "wrong_value", "component": "R2", "detail": {"factor": 0.1}},
            "dc_visible": True,
            "indistinguishable_from": [
                {"type": "wrong_value", "component": "R1", "detail": {"factor": 10}},
            ],
        },
    )
    assert diagnosis["measurements"] == 2


@pytest.mark.ngspice
def test_frozen_suite_dc_visible_accuracy():
    results = []
    for path in sorted(Path("scenarios/generated").glob("*/dut.cir")):
        diagnosis = baseline.diagnose(path.parent.name.rsplit("-", 1)[0], path.read_text())
        truth = json.loads(path.with_name("truth.json").read_text())
        if truth["dc_visible"]:
            results.append((path.parent.name, score(diagnosis, truth)))
    assert results
    assert sum(correct for _, correct in results) / len(results) >= 0.9, results


@pytest.mark.parametrize("name", list_circuits())
def test_healthy_rounded_measurements_use_tolerance(name, monkeypatch):
    circuit = load_circuit(name)
    measured = []

    def measure(node):
        measured.append(node)
        return float(f"{circuit.expected[node]:.4g}")

    monkeypatch.setattr(baseline, "_dictionary", lambda name: ())
    monkeypatch.setattr(
        baseline,
        "sim_bench",
        lambda *a, **kw: SimpleNamespace(meter=SimpleNamespace(measure_voltage=measure)),
    )
    diagnosis = baseline.diagnose(name, "opaque DUT")
    assert diagnosis["fault_type"] == "none"
    assert measured == list(circuit.probe_nodes)
    assert diagnosis["measurements"] == len(measured)


def test_dictionary_cached_failures_skipped_ties_keep_catalog_order(monkeypatch, caplog):
    baseline._dictionary.cache_clear()
    circuit = load_circuit("divider")
    first = Fault("open", "R1", {"pin": 0})
    failed = Fault("short", "R1", {})
    second = Fault("open", "R2", {"pin": 0})
    monkeypatch.setattr(baseline, "catalog", lambda c: [first, failed, second])
    calls = []

    def simulate(netlist, info):
        calls.append(netlist)
        if "RSHORT" in netlist:
            raise NgspiceError("synthetic failure")
        return {"in": 5.0, "out": 0.0}

    monkeypatch.setattr(baseline, "simulate_probes", simulate)
    monkeypatch.setattr(
        baseline,
        "sim_bench",
        lambda *a, **kw: SimpleNamespace(
            meter=SimpleNamespace(measure_voltage=lambda n: 5.0 if n == "in" else 0.0)
        ),
    )
    try:
        for _ in range(2):
            diagnosis = baseline.diagnose(circuit.name, "opaque DUT")
            assert diagnosis["component"] == "R1"
            assert diagnosis["fault_type"] == "open"
        assert len(calls) == 3
        assert "synthetic failure" in caplog.text
    finally:
        baseline._dictionary.cache_clear()


def test_candidate_normalization_and_near_zero_floor(monkeypatch):
    first = Fault("open", "R1", {})
    second = Fault("short", "R2", {})
    measured = {"in": 5.0, "out": 0.1}
    monkeypatch.setattr(
        baseline,
        "sim_bench",
        lambda *a, **kw: SimpleNamespace(
            meter=SimpleNamespace(measure_voltage=measured.__getitem__)
        ),
    )
    # Raw distance prefers 0.01; candidate-normalized distance prefers 0.5.
    monkeypatch.setattr(
        baseline,
        "_dictionary",
        lambda name: ((first, {"in": 5.0, "out": 0.01}), (second, {"in": 5.0, "out": 0.5})),
    )
    assert baseline.diagnose("divider", "opaque DUT")["component"] == "R2"
    # The 0.1 V denominator floor lets a zero-volt candidate win here.
    measured["out"] = 0.01
    monkeypatch.setattr(
        baseline,
        "_dictionary",
        lambda name: ((first, {"in": 5.0, "out": 0.0}), (second, {"in": 5.0, "out": 0.04})),
    )
    assert baseline.diagnose("divider", "opaque DUT")["component"] == "R1"


@pytest.mark.parametrize("tool_set", ["scope", "full"])
def test_tool_baseline_current_normalization_and_measurements(monkeypatch, tool_set):
    from benchagent.eval import visibility

    first = Fault("open", "R1", {})
    second = Fault("short", "R2", {})
    # Scaling by a 1 µA floor makes the smaller absolute current discrepancy win.
    measured = {"v:out": 1, "i:r1": 0.1e-6}
    monkeypatch.setattr(visibility, "observe", lambda *a: measured)
    monkeypatch.setattr(visibility, "reference", lambda *a: {"v:out": 0, "i:r1": 0})
    monkeypatch.setattr(
        visibility,
        "dictionary",
        lambda *a: ((first, {"v:out": 1, "i:r1": 0}), (second, {"v:out": 1, "i:r1": 0.4e-6})),
    )
    prediction = baseline.diagnose("divider", "dut", tool_set)
    assert prediction["component"] == "R1"
    assert prediction["measurements"] == (7 if tool_set == "full" else 4)
