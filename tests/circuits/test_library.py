"""Packaged circuit metadata and real reference operating points."""

import os
import shutil

import pytest

from benchagent.circuits import list_circuits, load_circuit, load_reference
from benchagent.instruments.ngspice import run_op
from benchagent.instruments.sim import SimBackend, UnknownNodeError

CIRCUITS = ["divider", "led_driver", "opamp_noninv", "rc_filter", "regulator"]


@pytest.fixture
def ngspice_available():
    if shutil.which("ngspice") is None:
        if os.environ.get("REQUIRE_NGSPICE") == "1":
            pytest.fail("REQUIRE_NGSPICE=1 but ngspice is missing")
        pytest.skip("ngspice is not installed")


def test_list_circuits():
    assert list_circuits() == CIRCUITS


@pytest.mark.parametrize("name", CIRCUITS)
def test_metadata(name):
    circuit = load_circuit(name)
    assert circuit.name == name
    assert circuit.description
    assert circuit.netlist == load_reference(name)
    assert isinstance(circuit.probe_nodes, tuple)
    assert isinstance(circuit.fault_targets, tuple)
    assert set(circuit.expected) == set(circuit.probe_nodes)
    # Only top-level elements can be fault targets or the controlled supply.
    elements = {}
    for line in circuit.netlist.splitlines()[1:]:
        tokens = line.split()
        if tokens and tokens[0].lower() == ".subckt":
            break
        if tokens and not tokens[0].startswith(("*", ".")):
            elements[tokens[0]] = tokens
    assert set(circuit.fault_targets) <= elements.keys()
    assert all(not target.upper().startswith(("V", "X")) for target in circuit.fault_targets)
    assert circuit.supply in elements
    assert circuit.supply.upper().startswith("V")


@pytest.mark.parametrize("name", ["../divider", "", "divider/other"])
def test_invalid_circuit_name(name):
    with pytest.raises(ValueError):
        load_circuit(name)


def test_missing_circuit():
    with pytest.raises(FileNotFoundError):
        load_circuit("nonexistent")


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
@pytest.mark.parametrize("name", CIRCUITS)
def test_reference_operating_point(name):
    circuit = load_circuit(name)
    voltages = run_op(circuit.netlist)
    assert set(circuit.probe_nodes) <= voltages.keys()
    for node, expected in circuit.expected.items():
        assert voltages[node] == pytest.approx(expected, rel=0.01)


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
@pytest.mark.parametrize(
    ("name", "hand_estimate"), [("divider", 2.5), ("rc_filter", 5 * 10 / 11), ("opamp_noninv", 3)]
)
def test_hand_estimated_output(name, hand_estimate):
    assert run_op(load_reference(name))["out"] == pytest.approx(hand_estimate, rel=0.02)


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
@pytest.mark.parametrize("name", ["divider", "opamp_noninv"])
def test_hidden_dut_nodes(name):
    circuit = load_circuit(name)
    dut = circuit.netlist
    if name == "divider":
        dut = dut.replace("R2 out 0 10k", "R2 out_open1 0 10k\nROPEN_1 out out_open1 1G")
        hidden = "out_open1"
    else:
        hidden = "x1.int"
    assert hidden in run_op(dut)
    sim = SimBackend(dut, probe_nodes=circuit.probe_nodes)
    assert isinstance(sim.measure_voltage("out"), float)
    for node in [hidden, "missing"]:
        with pytest.raises(UnknownNodeError) as exc:
            sim.measure_voltage(node)
        assert exc.value.valid_nodes == sorted(["0", *circuit.probe_nodes])
        assert hidden not in exc.value.valid_nodes
        assert hidden not in str(exc.value).split("valid nodes:")[1]
