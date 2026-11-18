"""Common interface for bench instruments."""

from abc import ABC, abstractmethod


class Instrument(ABC):
    """Measurements and supply control exposed by an instrument backend."""

    @abstractmethod
    def measure_voltage(self, node: str) -> float:
        """Return the node voltage relative to ground, in volts."""

    @abstractmethod
    def measure_current(self, element: str) -> float:
        """Return the current through an element, in amperes."""

    @abstractmethod
    def capture_waveform(
        self, node: str, t_stop: float, t_step: float
    ) -> list[tuple[float, float]]:
        """Return (seconds, volts) samples through t_stop with t_step in seconds."""

    @abstractmethod
    def set_supply(self, volts: float, current_limit: float) -> None:
        """Set supply voltage in volts and current limit in amperes."""
