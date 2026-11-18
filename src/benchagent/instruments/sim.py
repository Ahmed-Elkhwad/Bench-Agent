"""Instrument backend for a simulated device under test (DUT)."""

from typing import Any

from benchagent.instruments.base import Bench, Meter, PowerSupply, Scope
from benchagent.instruments.ngspice import run_op


class UnknownNodeError(ValueError):
    """A measurement requested a node absent from the DUT simulation."""

    def __init__(self, node: str, valid_nodes: list[str]) -> None:
        self.valid_nodes = sorted(valid_nodes)
        super().__init__(f"Unknown node {node!r}; valid nodes: {', '.join(self.valid_nodes)}")


class SimBackend(PowerSupply, Meter, Scope):
    """Lazily simulate a DUT and cache its operating-point measurements."""

    def __init__(self, dut_netlist: str) -> None:
        self._dut_netlist = dut_netlist
        self._voltages: dict[str, float] | None = None

    def measure_voltage(self, node: str) -> float:
        """Return voltage relative to ground in volts, rounded to four significant figures."""
        if self._voltages is None:
            self._voltages = run_op(self._dut_netlist)
        try:
            voltage = self._voltages[node.lower()]
        except KeyError as exc:
            raise UnknownNodeError(node, list(self._voltages)) from exc
        return float(f"{voltage:.4g}")

    def measure_current(self, element: str) -> float:
        """Return current in amperes (not implemented yet)."""
        raise NotImplementedError("Week 2")

    def capture_waveform(
        self, node: str, t_stop: float, t_step: float
    ) -> list[tuple[float, float]]:
        """Return (seconds, volts) samples (not implemented yet)."""
        raise NotImplementedError("Week 2")

    def set_supply(self, volts: float, current_limit: float) -> None:
        """Set volts and current limit in amperes (not implemented yet)."""
        raise NotImplementedError("Week 2")

    def set_output(self, enabled: bool) -> None:
        """Enable or disable the supply output (not implemented yet)."""
        raise NotImplementedError("Week 2")


def sim_bench(dut_netlist: str, **kwargs: Any) -> Bench:
    """Build a bench whose roles share one simulated circuit and its state."""
    sim = SimBackend(dut_netlist, **kwargs)
    return Bench(meter=sim, supply=sim, scope=sim)
