"""Instrument backend for a simulated device under test (DUT)."""

import math
import re
from collections.abc import Sequence
from typing import Any

from benchagent.instruments.base import Bench, Meter, PowerSupply, Scope
from benchagent.instruments.ngspice import OpResult, run_op_full, run_transient


class UnknownNodeError(ValueError):
    """A measurement requested a node unavailable to the probe."""

    def __init__(self, node: str, valid_nodes: list[str]) -> None:
        self.valid_nodes = sorted(valid_nodes)
        super().__init__(f"Unknown node {node!r}; valid nodes: {', '.join(self.valid_nodes)}")


class UnknownElementError(ValueError):
    """A current measurement requested an element unavailable to the probe."""

    def __init__(self, element: str, valid_elements: list[str]) -> None:
        self.valid_elements = sorted(valid_elements)
        super().__init__(
            f"Unknown element {element!r}; valid elements: {', '.join(self.valid_elements)}"
        )


def _components(netlist: str) -> dict[str, list[str]]:
    """Read top-level devices, excluding subcircuit definitions and controls."""
    components = {}
    depth = 0
    in_control = False
    for line in netlist.splitlines()[1:]:
        tokens = line.split()
        if not tokens:
            continue
        name = tokens[0].lower()
        if name == ".subckt":
            depth += 1
        elif name == ".ends":
            depth -= 1
        elif name == ".control":
            in_control = True
        elif name == ".endc":
            in_control = False
        elif not depth and not in_control and name[0].isalpha():
            components[name] = tokens
    return components


def _dc_value(tokens: list[str]) -> float:
    value = tokens[4] if tokens[3].lower() == "dc" else tokens[3]
    match = re.fullmatch(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?)([a-z]*)", value.lower())
    if not match:
        raise ValueError("Supply must have a numeric DC value")
    scales = {
        "": 1,
        "t": 1e12,
        "g": 1e9,
        "meg": 1e6,
        "k": 1e3,
        "m": 1e-3,
        "u": 1e-6,
        "n": 1e-9,
        "p": 1e-12,
        "f": 1e-15,
    }
    if match[2] not in scales:
        raise ValueError("Unsupported supply DC suffix")
    return float(match[1]) * scales[match[2]]


class SimBackend(PowerSupply, Meter, Scope):
    """Lazily simulate a DUT and cache its operating-point measurements."""

    def __init__(
        self,
        dut_netlist: str,
        probe_nodes: Sequence[str] | None = None,
        probe_elements: Sequence[str] | None = None,
        supply: str | None = None,
    ) -> None:
        self._dut_netlist = dut_netlist
        self._probe_nodes = (
            None
            if probe_nodes is None
            else {"0", *(node.lower() for node in probe_nodes if "_open" not in node.lower())}
        )
        components = _components(dut_netlist)
        self._probe_elements = (
            {name for name in components if not name.startswith(("x", "ropen_", "rshort_"))}
            if probe_elements is None
            else {
                name.lower()
                for name in probe_elements
                if not name.lower().startswith(("x", "ropen_", "rshort_"))
            }
        )
        self._supply = supply.lower() if supply is not None else None
        if self._supply is not None:
            if not self._supply.startswith("v") or self._supply not in components:
                raise ValueError("Supply must name a top-level voltage source")
            self._supply_volts = _dc_value(components[self._supply])
        self.current_limit: float | None = None
        self._output_enabled = True
        self._op: OpResult | None = None

    def _operating_point(self) -> OpResult:
        if self._op is None:
            self._op = run_op_full(self._dut_netlist)
        return self._op

    def measure_voltage(self, node: str) -> float:
        """Return voltage relative to ground in volts, rounded to four significant figures."""
        if self._probe_nodes is not None and node.lower() not in self._probe_nodes:
            raise UnknownNodeError(node, list(self._probe_nodes))
        voltages = {
            name: value
            for name, value in self._operating_point().voltages.items()
            if "_open" not in name.lower()
        }
        try:
            voltage = voltages[node.lower()]
        except KeyError as exc:
            valid_nodes = voltages if self._probe_nodes is None else self._probe_nodes
            raise UnknownNodeError(node, list(valid_nodes)) from exc
        return float(f"{voltage:.4g}")

    def measure_current(self, element: str) -> float:
        """Return amperes rounded to four significant figures, case-insensitively.

        For two-terminal parts positive flows from the first-listed node to the
        second. For Q devices positive collector current flows into the collector.
        For V sources positive means delivering current (negated SPICE branch
        current). X instances have no single scalar current; their internal device
        currents are deliberately unavailable through the probe interface.
        """
        name = element.lower()
        if name not in self._probe_elements:
            raise UnknownElementError(element, list(self._probe_elements))
        currents = self._operating_point().currents
        if name not in currents:
            raise ValueError(f"Current unavailable for element {element!r}")
        return float(f"{currents[name]:.4g}")

    def capture_waveform(
        self, node: str, t_stop: float, t_step: float
    ) -> list[tuple[float, float]]:
        """Return adaptive (seconds, volts) samples of a supply power-on step.

        t_step is ngspice's requested time step; additional points resolve edges.
        The configured supply rises in 1 microsecond and stays high through t_stop.
        """
        if not all(math.isfinite(t) and t > 0 for t in (t_stop, t_step)):
            raise ValueError("Waveform times must be finite and positive")
        if t_stop / t_step > 10_000:
            raise ValueError("Waveform requests may not exceed 10,000 time steps")
        self.measure_voltage(node)  # Apply the same probe filtering as DC measurements.
        self._require_supply()
        volts = self._supply_volts if self._output_enabled else 0.0
        duration = max(2 * t_stop, 1.0)
        netlist = self._with_supply(
            f"PULSE(0 {volts:.17g} 0 1u 1u {duration:.17g} {2 * duration:.17g})"
        )
        return run_transient(netlist, node.lower(), t_stop, t_step)

    def set_supply(self, volts: float, current_limit: float) -> None:
        """Set DC volts and store current_limit in amperes without enforcing it."""
        self._require_supply()
        self._supply_volts = volts
        self.current_limit = current_limit
        self._apply_supply()

    def set_output(self, enabled: bool) -> None:
        """Apply 0 V when off, or restore the last DC setting when on."""
        self._require_supply()
        self._output_enabled = enabled
        self._apply_supply()

    def _require_supply(self) -> None:
        if self._supply is None:
            raise ValueError("No supply source configured")

    def _with_supply(self, value: str) -> str:
        lines = self._dut_netlist.splitlines()
        depth = 0
        in_control = False
        for index, line in enumerate(lines[1:], start=1):
            tokens = line.split()
            if not tokens:
                continue
            name = tokens[0].lower()
            if name == ".subckt":
                depth += 1
            elif name == ".ends":
                depth -= 1
            elif name == ".control":
                in_control = True
            elif name == ".endc":
                in_control = False
            elif not depth and not in_control and name == self._supply:
                lines[index] = " ".join([*tokens[:3], value])
                return "\n".join(lines) + "\n"
        raise ValueError("Configured supply source not found")

    def _apply_supply(self) -> None:
        volts = self._supply_volts if self._output_enabled else 0.0
        self._dut_netlist = self._with_supply(f"DC {volts:.17g}")
        self._op = None


def exposed_elements(reference_netlist: str) -> tuple[str, ...]:
    """Only reference top-level parts with a scalar current, never fault helpers."""
    return tuple(
        name
        for name in _components(reference_netlist)
        if not name.startswith(("x", "ropen_", "rshort_"))
    )


def sim_bench(dut_netlist: str, **kwargs: Any) -> Bench:
    """Build a bench whose roles share one simulated circuit and its state."""
    sim = SimBackend(dut_netlist, **kwargs)
    return Bench(meter=sim, supply=sim, scope=sim)
