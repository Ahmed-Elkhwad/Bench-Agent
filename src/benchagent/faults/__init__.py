"""Deterministic single-fault catalog and pure SPICE netlist transforms."""

import math
import re
from dataclasses import dataclass
from typing import Any, Literal

from benchagent.circuits import CircuitInfo
from benchagent.instruments.sim import SimBackend, _components

FaultType = Literal["open", "short", "wrong_value", "swapped", "none"]


@dataclass(frozen=True)
class Fault:
    """One fault; pin indices are zero-based in SPICE terminal order."""

    type: FaultType
    component: str
    detail: dict[str, Any]


def parse_value(value: str) -> float:
    """Parse a numeric SPICE value (M is milli; MEG is mega)."""
    match = re.fullmatch(
        r"([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?)(meg|[tgkmunpf]?)",
        value.strip(),
        re.IGNORECASE,
    )
    if match is None:
        raise ValueError(f"Unsupported SPICE value: {value!r}")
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
    result = float(match[1]) * scales[match[2].lower()]
    if not math.isfinite(result):
        raise ValueError("SPICE values must be finite")
    return result


def format_value(value: float) -> str:
    """Format a finite numeric value as an unambiguous SPICE number."""
    if not math.isfinite(value):
        raise ValueError("SPICE values must be finite")
    return f"{value:.4g}"


def catalog(circuit: CircuitInfo) -> list[Fault]:
    """Return all single faults in metadata, pin, factor and partner order.

    Each swapped pair occurs once, at its first target in metadata order.
    Sources and subcircuit instances are excluded even if metadata lists them.
    """
    parts = _components(circuit.netlist)
    targets = [
        parts[name.lower()]
        for name in circuit.fault_targets
        if name.lower() in parts and name[0].upper() in "RCDQ"
    ]
    faults = []
    for index, part in enumerate(targets):
        name, kind = part[0], part[0][0].upper()
        pins = range(3 if kind == "Q" else 1 if kind == "D" else 2)
        faults.extend(Fault("open", name, {"pin": pin}) for pin in pins)
        pairs = [[0, 2], [1, 2]] if kind == "Q" else [[0, 1]]
        faults.extend(Fault("short", name, {"pins": pair}) for pair in pairs)
        if kind in "RC":
            for factor in (0.1, 0.47, 2.2, 10):
                faults.append(
                    Fault(
                        "wrong_value",
                        name,
                        {
                            "from": part[3],
                            "to": format_value(parse_value(part[3]) * factor),
                            "factor": factor,
                        },
                    )
                )
            for partner in targets[index + 1 :]:
                if partner[0][0].upper() == kind and parse_value(partner[3]) != parse_value(
                    part[3]
                ):
                    faults.append(Fault("swapped", name, {"with": partner[0]}))
    return faults


def inject(netlist: str, fault: Fault) -> str:
    """Transform a top-level device while preserving the SPICE title line."""
    if fault.type == "none":
        return netlist
    parts = _components(netlist)
    name = fault.component.lower()
    if name not in parts or name[0] not in "rcdq":
        raise ValueError(f"Unsupported fault target: {fault.component}")
    part = parts[name].copy()
    replacements = {}
    helper = None
    if fault.type in ("open", "short"):
        k = 1
        # Reserve helper names and nodes case-insensitively, including existing faults.
        tokens = set(netlist.lower().split())
        while (
            f"ropen_{k}" in tokens
            or f"rshort_{k}" in tokens
            or any(f"_open{k}" in token for token in tokens)
        ):
            k += 1
        pin_count = 3 if name[0] == "q" else 2
        pins = [fault.detail["pin"]] if fault.type == "open" else fault.detail.get("pins", [0, 1])
        if any(type(pin) is not int or not 0 <= pin < pin_count for pin in pins):
            raise ValueError("Fault pin out of range")
        if fault.type == "open":
            pin = pins[0] + 1
            original = part[pin]
            part[pin] = f"{original}_open{k}"
            helper = f"ROPEN_{k} {part[pin]} {original} 1G"
        else:
            if len(pins) != 2 or pins[0] == pins[1]:
                raise ValueError("A short requires two distinct pins")
            helper = f"RSHORT_{k} {part[pins[0] + 1]} {part[pins[1] + 1]} 1m"
    elif fault.type == "wrong_value":
        if name[0] not in "rc":
            raise ValueError("Only resistors and capacitors have replaceable values")
        parse_value(fault.detail["to"])
        part[3] = fault.detail["to"]
    elif fault.type == "swapped":
        partner_name = fault.detail["with"].lower()
        partner = parts.get(partner_name, []).copy()
        if name[0] not in "rc" or not partner or partner_name[0] != name[0]:
            raise ValueError("Swaps require two same-kind R/C targets")
        part[3], partner[3] = partner[3], part[3]
        replacements[partner_name] = partner
    else:
        raise ValueError(f"Unsupported fault type: {fault.type}")
    replacements[name] = part
    lines = netlist.splitlines()
    depth = 0
    in_control = False
    for index, line in enumerate(lines[1:], 1):
        words = line.split()
        token = words[0].lower() if words else ""
        if token == ".subckt":
            depth += 1
        elif token == ".ends":
            depth -= 1
        elif token == ".control":
            in_control = True
        elif token == ".endc":
            in_control = False
        elif not depth and not in_control and token in replacements:
            lines[index] = " ".join(replacements[token])
        elif token == ".end" and helper is not None:
            lines[index] = helper + "\n" + line
            helper = None
    if helper is not None:
        lines.append(helper)
    return "\n".join(lines) + "\n"


def simulate_probes(netlist: str, circuit: CircuitInfo) -> dict[str, float]:
    """Return only the reference's accessible DC probe voltages."""
    sim = SimBackend(
        netlist, probe_nodes=circuit.probe_nodes, probe_elements=tuple(_components(circuit.netlist))
    )
    return {node: sim.measure_voltage(node) for node in circuit.probe_nodes}
