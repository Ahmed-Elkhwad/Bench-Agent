"""Offline instrument contract tests and real divider simulations."""

import os
import shutil
from unittest.mock import patch

import pytest

from benchagent.circuits import load_reference
from benchagent.instruments.base import Bench, Meter, PowerSupply, Scope
from benchagent.instruments.ngspice import NgspiceError, run_op
from benchagent.instruments.sim import SimBackend, UnknownNodeError, sim_bench


@pytest.fixture
def ngspice_available():
    if shutil.which("ngspice") is None:
        if os.environ.get("REQUIRE_NGSPICE") == "1":
            pytest.fail("REQUIRE_NGSPICE=1 but ngspice is missing")
        pytest.skip("ngspice is not installed")


@pytest.mark.parametrize("role", [PowerSupply, Meter, Scope])
def test_role_is_abstract(role):
    with pytest.raises(TypeError):
        role()


def test_bench_optional_roles():
    meter = SimBackend("DUT")
    bench = Bench(meter=meter)
    assert bench.meter is meter
    assert bench.supply is None
    assert bench.scope is None


def test_sim_bench_shares_one_backend():
    with patch("benchagent.instruments.sim.run_op", return_value={"out": 2.5}) as op:
        bench = sim_bench("DUT")
        assert isinstance(bench, Bench)
        assert isinstance(bench.meter, Meter)
        assert isinstance(bench.supply, PowerSupply)
        assert isinstance(bench.scope, Scope)
        assert bench.meter is bench.supply is bench.scope
        op.assert_not_called()
        assert bench.meter.measure_voltage("out") == 2.5
        op.assert_called_once_with("DUT")


def test_lazy_cached_case_insensitive_and_rounded():
    with patch(
        "benchagent.instruments.sim.run_op", return_value={"out": 0.45454545, "0": 0.0}
    ) as op:
        instrument = SimBackend("DUT")
        op.assert_not_called()
        assert instrument.measure_voltage("OUT") == 0.4545
        assert instrument.measure_voltage("out") == 0.4545
        assert instrument.measure_voltage("0") == 0.0
        op.assert_called_once_with("DUT")
        with pytest.raises(UnknownNodeError, match="valid nodes: 0, out") as exc:
            instrument.measure_voltage("missing")
        assert exc.value.valid_nodes == ["0", "out"]


def test_future_operations():
    instrument = SimBackend("DUT", probe_elements=["R1", "R2"])
    for operation, args in [
        (instrument.measure_current, ("R1",)),
        (instrument.capture_waveform, ("out", 1.0, 0.01)),
        (instrument.set_supply, (5.0, 0.1)),
        (instrument.set_output, (False,)),
    ]:
        with pytest.raises(NotImplementedError, match="^Week 2$"):
            operation(*args)


@pytest.mark.parametrize("probe_nodes", [[], ["OUT", "out"]])
def test_probe_allowlist_is_case_insensitive_and_allows_ground(probe_nodes):
    with patch(
        "benchagent.instruments.sim.run_op",
        return_value={"out": 2.5, "hidden": 3.0, "0": 0.0},
    ) as op:
        instrument = SimBackend("DUT", probe_nodes=probe_nodes)
        probe_nodes.append("hidden")  # Mutating the caller's list must not widen access.
        with pytest.raises(UnknownNodeError) as exc:
            instrument.measure_voltage("hidden")
        op.assert_not_called()
        assert "hidden" not in exc.value.valid_nodes
        assert instrument.measure_voltage("0") == 0.0
        if "OUT" in probe_nodes:
            assert instrument.measure_voltage("OUT") == 2.5
        else:
            with pytest.raises(UnknownNodeError):
                instrument.measure_voltage("out")


def test_missing_allowed_node_does_not_list_hidden_nodes():
    with patch("benchagent.instruments.sim.run_op", return_value={"hidden": 3.0, "0": 0.0}):
        instrument = SimBackend("DUT", probe_nodes=["out"])
        with pytest.raises(UnknownNodeError) as exc:
            instrument.measure_voltage("out")
        assert exc.value.valid_nodes == ["0", "out"]


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
@pytest.mark.parametrize(
    ("original", "replacement", "expected", "tolerance"),
    [
        ("10k", "10k", 2.5, 1e-4),
        ("R2 out 0 10k", "R2 out 0 1k", 0.4545, 1e-4),
        ("R1 in out 10k", "R1 in out 1G", 0.0, 1e-4),
    ],
)
def test_divider(original, replacement, expected, tolerance):
    dut = load_reference("divider").replace(original, replacement)
    instrument = SimBackend(dut)
    assert instrument.measure_voltage("OUT") == pytest.approx(expected, abs=tolerance)
    assert instrument.measure_voltage("in") == 5.0
    assert instrument.measure_voltage("0") == 0.0


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
def test_real_unknown_node():
    with pytest.raises(UnknownNodeError, match="valid nodes: 0, in, out"):
        SimBackend(load_reference("divider")).measure_voltage("missing")


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
def test_real_malformed_divider():
    netlist = load_reference("divider").replace("R2 out 0 10k", "R2 out 0")
    with pytest.raises(NgspiceError, match="r2 out 0.*ignored"):
        run_op(netlist)


def test_reference_resource():
    reference = load_reference("divider")
    assert "V1 in 0 DC 5" in reference
    assert ".control" not in reference.lower()
    with pytest.raises(FileNotFoundError):
        load_reference("nonexistent")
    with pytest.raises(ValueError):
        load_reference("../divider")
