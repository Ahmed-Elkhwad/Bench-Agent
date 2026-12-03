"""Offline instrument contract tests and real divider simulations."""

import os
import shutil
from unittest.mock import patch

import pytest

from benchagent.circuits import load_reference
from benchagent.instruments.base import Bench, Meter, PowerSupply, Scope
from benchagent.instruments.ngspice import NgspiceError, OpResult, run_op
from benchagent.instruments.sim import SimBackend, UnknownElementError, UnknownNodeError, sim_bench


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
    with patch(
        "benchagent.instruments.sim.run_op_full", return_value=OpResult({"out": 2.5}, {})
    ) as op:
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
        "benchagent.instruments.sim.run_op_full",
        return_value=OpResult({"out": 0.45454545, "0": 0.0}, {}),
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


def test_supply_must_be_configured():
    instrument = SimBackend(load_reference("divider"))
    for operation, args in [
        (instrument.set_supply, (5.0, 0.1)),
        (instrument.set_output, (False,)),
    ]:
        with pytest.raises(ValueError, match="No supply"):
            operation(*args)


def test_current_is_cached_rounded_and_filtered():
    with patch(
        "benchagent.instruments.sim.run_op_full",
        return_value=OpResult({"out": 2.5}, {"r1": 0.000123456, "ropen_1": 1}),
    ) as op:
        allowed = ["R1"]
        instrument = SimBackend("DUT", probe_elements=allowed)
        allowed.append("ROPEN_1")
        with pytest.raises(UnknownElementError) as exc:
            instrument.measure_current("ROPEN_1")
        assert exc.value.valid_elements == ["r1"]
        op.assert_not_called()
        assert instrument.measure_current("R1") == 0.0001235
        assert instrument.measure_voltage("out") == 2.5
        op.assert_called_once()


@pytest.mark.parametrize("times", [(1, 0.00001), (0, 1), (1, 0), (-1, 1), (float("nan"), 1)])
def test_invalid_waveform_times(times):
    with pytest.raises(ValueError):
        SimBackend("DUT").capture_waveform("out", *times)


@pytest.mark.parametrize("probe_nodes", [[], ["OUT", "out"]])
def test_probe_allowlist_is_case_insensitive_and_allows_ground(probe_nodes):
    with patch(
        "benchagent.instruments.sim.run_op_full",
        return_value=OpResult({"out": 2.5, "hidden": 3.0, "0": 0.0}, {}),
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
    with patch(
        "benchagent.instruments.sim.run_op_full",
        return_value=OpResult({"hidden": 3.0, "0": 0.0}, {}),
    ):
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


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
def test_divider_current_supply_and_shared_roles():
    bench = sim_bench(load_reference("divider"), supply="V1")
    assert bench.meter.measure_current("R1") == pytest.approx(0.00025)
    assert bench.meter.measure_current("v1") == pytest.approx(0.00025)
    bench.supply.set_supply(10, 1e-12)  # Stored only: even a tiny limit must not clamp.
    assert bench.supply.current_limit == 1e-12
    assert bench.meter.measure_voltage("out") == 5.0
    assert bench.meter.measure_current("R1") == pytest.approx(0.0005)
    bench.supply.set_output(False)
    assert bench.meter.measure_voltage("out") == pytest.approx(0, abs=1e-10)
    assert bench.meter.measure_current("V1") == pytest.approx(0, abs=1e-10)
    bench.supply.set_supply(8, 0.1)
    assert bench.meter.measure_voltage("out") == pytest.approx(0, abs=1e-10)
    bench.supply.set_output(True)
    assert bench.meter.measure_voltage("out") == 4.0
    bench.supply.set_supply(10, 0.1)
    assert bench.meter.measure_voltage("out") == 5.0


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
def test_led_and_collector_currents():
    instrument = SimBackend(load_reference("led_driver"))
    assert instrument.measure_current("d1") == pytest.approx(0.013, rel=0.2)
    assert instrument.measure_current("Q1") == pytest.approx(instrument.measure_current("D1"))


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
def test_rc_power_on_waveform():
    instrument = SimBackend(load_reference("rc_filter"), supply="v1", probe_nodes=["in", "out"])
    samples = instrument.capture_waveform("OUT", 0.005, 0.00001)
    assert samples[0] == (0.0, 0.0)
    assert samples[-1][0] == pytest.approx(0.005)
    assert samples[-1][1] == pytest.approx(4.54545, rel=0.01)
    tau = (1000 * 10000 / 11000) * 1e-6
    time, volts = min(samples, key=lambda point: abs(point[0] - tau))
    assert time == pytest.approx(tau, rel=0.02)
    assert volts == pytest.approx(4.54545 * 0.6321, rel=0.1)
    assert instrument.measure_voltage("out") == 4.545  # Capture leaves DC state intact.
    instrument.set_output(False)
    assert all(abs(v) < 1e-10 for _, v in instrument.capture_waveform("out", 0.001, 0.00001))
    with pytest.raises(UnknownNodeError) as exc:
        instrument.capture_waveform("hidden_open1", 0.001, 0.00001)
    assert exc.value.valid_nodes == ["0", "in", "out"]


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
def test_fault_helpers_and_subcircuit_devices_stay_hidden():
    dut = (
        load_reference("divider")
        .replace("R2 out 0", "R2 out_open1 0")
        .replace(".end", "ROPEN_1 out out_open1 1G\n.end")
    )
    instrument = SimBackend(dut, probe_nodes=["in", "out"])
    assert instrument.measure_current("R2") > 0
    with pytest.raises(UnknownElementError) as exc:
        instrument.measure_current("ROPEN_1")
    assert "ropen_1" not in exc.value.valid_elements
    opamp = SimBackend(load_reference("opamp_noninv"))
    with pytest.raises(UnknownElementError) as exc:
        opamp.measure_current("r.x1.rin")
    assert "rin" not in exc.value.valid_elements
    with pytest.raises(UnknownElementError, match="Unknown element"):
        opamp.measure_current("X1")


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
def test_supply_rewrite_preserves_other_sources_and_subcircuits():
    netlist = (
        """* Sources with the same local name
.subckt BUFFER a b
V1 a b DC 1
.ends BUFFER
V1 in 0 DC 5
VCTL ctl 0 DC 3.3
R1 in out 10k
R2 out 0 10k
"""
        + ".end\n"
    )
    instrument = SimBackend(netlist, supply="v1")
    instrument.set_output(False)
    assert instrument.measure_voltage("out") == pytest.approx(0)
    instrument.set_output(True)
    assert instrument.measure_voltage("out") == 2.5
    instrument.set_supply(10, 0.1)
    assert instrument.measure_voltage("out") == 5.0
    assert instrument.measure_voltage("ctl") == 3.3
    assert "V1 a b DC 1" in instrument._dut_netlist


@pytest.mark.ngspice
@pytest.mark.usefixtures("ngspice_available")
def test_reversed_resistor_current_and_capacitor():
    netlist = load_reference("rc_filter").replace("R1 in out", "R1 out in")
    instrument = SimBackend(netlist)
    assert instrument.measure_current("r1") == pytest.approx(-0.0004545)
    assert instrument.measure_current("c1") == 0.0
