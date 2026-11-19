"""Catalog coverage, SPICE transforms, value units and probe isolation."""

from dataclasses import replace

import pytest

from benchagent.circuits import list_circuits, load_circuit
from benchagent.faults import Fault, catalog, format_value, inject, parse_value, simulate_probes
from benchagent.instruments.sim import SimBackend, UnknownElementError, UnknownNodeError


@pytest.mark.parametrize(
    "text,value",
    [
        ("1m", 0.001),
        ("1meg", 1e6),
        ("1MEG", 1e6),
        ("10k", 10000),
        ("4.7u", 4.7e-6),
        ("2n", 2e-9),
        ("3p", 3e-12),
        ("1G", 1e9),
        ("-2.2e-3", -0.0022),
        ("0", 0),
        (".47K", 470),
    ],
)
def test_value_round_trip(text, value):
    assert parse_value(text) == pytest.approx(value)
    assert parse_value(format_value(parse_value(text))) == pytest.approx(value)


@pytest.mark.parametrize("text", ["1banana", "NaN", "inf", "", "1k 2k"])
def test_invalid_values(text):
    with pytest.raises(ValueError):
        parse_value(text)


@pytest.mark.parametrize("value", [float("inf"), float("nan")])
def test_invalid_format(value):
    with pytest.raises(ValueError):
        format_value(value)


@pytest.mark.parametrize(
    "fault,line,helper",
    [
        (Fault("open", "R2", {"pin": 0}), "R2 out_open1 0 10k", "ROPEN_1 out_open1 out 1G"),
        (Fault("short", "R2", {"pins": [0, 1]}), "R2 out 0 10k", "RSHORT_1 out 0 1m"),
        (Fault("wrong_value", "R2", {"to": "1k"}), "R2 out 0 1k", None),
        (Fault("swapped", "R1", {"with": "R2"}), "R1 in out 2k", None),
    ],
)
def test_inject_text(fault, line, helper):
    reference = load_circuit("divider").netlist
    if fault.type == "swapped":
        reference = reference.replace("R2 out 0 10k", "R2 out 0 2k")
    dut = inject(reference, fault)
    assert dut.splitlines()[0] == reference.splitlines()[0]
    assert line in dut.splitlines()
    if helper:
        assert helper in dut.splitlines()
        assert dut.index(helper) < dut.lower().index(".end")
    if fault.type == "swapped":
        assert "R2 out 0 10k" in dut.splitlines()


def test_none_is_identity():
    reference = load_circuit("divider").netlist
    assert inject(reference, Fault("none", "", {})) is reference


def test_helpers_are_unique_and_subcircuit_definitions_unchanged():
    reference = "Title\n.subckt child a b\nR1 a b 1k\n.ends\nR1 in 0 2k\n.end\n"
    dut = inject(reference, Fault("open", "R1", {"pin": 0}))
    dut = inject(dut, Fault("open", "R1", {"pin": 1}))
    assert "R1 a b 1k" in dut
    assert "ROPEN_1 in_open1 in 1G" in dut
    assert "ROPEN_2 0_open2 0 1G" in dut
    assert dut.startswith("Title\n")


def test_catalog_is_complete_ordered_and_excludes_sources_and_opamps():
    divider = load_circuit("divider")
    faults = catalog(divider)
    assert faults == catalog(divider)
    assert len(faults) == 14  # Equal resistors cannot be swapped into a fault.
    assert [f.detail["pin"] for f in faults if f.type == "open"] == [0, 1, 0, 1]
    assert [
        f.detail["factor"] for f in faults if f.component == "R1" and f.type == "wrong_value"
    ] == [0.1, 0.47, 2.2, 10]
    opamp = load_circuit("opamp_noninv")
    assert not any(
        f.component.startswith(("X", "V"))
        for f in catalog(replace(opamp, fault_targets=(*opamp.fault_targets, "X1", "V1")))
    )
    led = catalog(load_circuit("led_driver"))
    assert [f.detail for f in led if f.component == "Q1"] == [
        {"pin": 0},
        {"pin": 1},
        {"pin": 2},
        {"pins": [0, 2]},
        {"pins": [1, 2]},
    ]
    assert [f.type for f in led if f.component == "D1"] == ["open", "short"]
    for name in list_circuits():
        faults = catalog(load_circuit(name))
        assert len({repr(f) for f in faults}) == len(faults)


@pytest.mark.ngspice
@pytest.mark.parametrize(
    "fault",
    [
        Fault("open", "R2", {"pin": 0}),
        Fault("short", "R2", {"pins": [0, 1]}),
        Fault("wrong_value", "R2", {"to": "1k"}),
        Fault("swapped", "R1", {"with": "R2"}),
        Fault("none", "", {}),
    ],
)
def test_injected_divider_simulates(fault):
    circuit = load_circuit("divider")
    probes = simulate_probes(inject(circuit.netlist, fault), circuit)
    assert set(probes) == set(circuit.probe_nodes)
    assert probes["in"] == 5
    if fault.type == "wrong_value":
        assert probes["out"] == pytest.approx(0.4545)


@pytest.mark.ngspice
@pytest.mark.parametrize("explicit", [False, True])
def test_helpers_cannot_be_probed_even_with_explicit_allowlists(explicit):
    circuit = load_circuit("divider")
    dut = inject(circuit.netlist, Fault("open", "R1", {"pin": 1}))
    kwargs = (
        {
            "probe_nodes": ["in", "out", "out_open1"],
            "probe_elements": ["R1", "R2", "ROPEN_1", "RSHORT_1"],
        }
        if explicit
        else {}
    )
    sim = SimBackend(dut, **kwargs)
    # A 1 GOhm open gives tens of microvolts, not an exact zero.
    assert sim.measure_voltage("out") == pytest.approx(50e-6, rel=0.01)
    with pytest.raises(UnknownNodeError) as exc:
        sim.measure_voltage("out_open1")
    assert all("_open" not in node for node in exc.value.valid_nodes)
    for helper in ("ROPEN_1", "RSHORT_1"):
        with pytest.raises(UnknownElementError) as exc:
            sim.measure_current(helper)
        assert all(not name.startswith(("ropen_", "rshort_")) for name in exc.value.valid_elements)
