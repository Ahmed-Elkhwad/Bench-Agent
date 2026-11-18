"""Common interface for bench instruments."""

from abc import ABC, abstractmethod
from dataclasses import dataclass


class PowerSupply(ABC):
    """Supply control exposed by a power supply backend."""

    @abstractmethod
    def set_supply(self, volts: float, current_limit: float) -> None:
        """Set supply voltage in volts and current limit in amperes."""

    @abstractmethod
    def set_output(self, enabled: bool) -> None:
        """Enable the output, or turn it off (0 V) when enabled is False."""


class Meter(ABC):
    """Measurements exposed by a digital multimeter backend."""

    @abstractmethod
    def measure_voltage(self, node: str) -> float:
        """Return the node voltage relative to ground, in volts."""

    @abstractmethod
    def measure_current(self, element: str) -> float:
        """Return the current through an element, in amperes.

        On a real board the circuit must be broken and the meter placed in series,
        so this measurement may be unavailable in human-probe mode.
        """


class Scope(ABC):
    """Waveform capture exposed by an oscilloscope backend."""

    @abstractmethod
    def capture_waveform(
        self, node: str, t_stop: float, t_step: float
    ) -> list[tuple[float, float]]:
        """Return (seconds, volts) samples through t_stop with t_step in seconds."""


@dataclass(frozen=True)
class Bench:
    """A required meter with optional power supply and oscilloscope."""

    meter: Meter
    supply: PowerSupply | None = None
    scope: Scope | None = None
