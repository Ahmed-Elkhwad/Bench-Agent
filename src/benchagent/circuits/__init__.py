"""Reference circuit designs, separate from the simulated DUT."""

import tomllib
from dataclasses import dataclass
from importlib.resources import files


@dataclass(frozen=True)
class CircuitInfo:
    """Reference design and the accessible probes, with expected DC volts."""

    name: str
    description: str
    supply: str
    probe_nodes: tuple[str, ...]
    fault_targets: tuple[str, ...]
    expected: dict[str, float]
    netlist: str


def list_circuits() -> list[str]:
    """Return packaged circuit names in sorted order."""
    resources = files(__package__)
    return sorted(
        resource.name.removesuffix(".toml")
        for resource in resources.iterdir()
        if resource.name.endswith(".toml")
        and resources.joinpath(resource.name.removesuffix(".toml") + ".cir").is_file()
    )


def load_circuit(name: str) -> CircuitInfo:
    """Load a reference netlist and its hand-written metadata."""
    netlist = load_reference(name)
    metadata = tomllib.loads(
        files(__package__).joinpath(f"{name}.toml").read_text(encoding="utf-8")
    )
    return CircuitInfo(
        name=name,
        description=metadata["description"],
        supply=metadata["supply"],
        probe_nodes=tuple(metadata["probe_nodes"]),
        fault_targets=tuple(metadata["fault_targets"]),
        expected={node: float(volts) for node, volts in metadata["expected"].items()},
        netlist=netlist,
    )


def load_reference(name: str) -> str:
    """Read a named reference circuit from the package's .cir resources."""
    if not name or any(
        character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
        for character in name
    ):
        raise ValueError("Circuit name must contain only letters, numbers, underscores or hyphens")
    return files(__package__).joinpath(f"{name}.cir").read_text(encoding="utf-8")
