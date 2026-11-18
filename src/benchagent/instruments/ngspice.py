"""Run ngspice in batch mode and parse DC measurements and transient waveforms."""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory


class NgspiceError(RuntimeError):
    """An operating-point simulation could not produce node voltages."""


@dataclass(frozen=True)
class OpResult:
    """DC volts and element amperes, keyed by lowercase names.

    Voltage-source currents are positive when delivering current. Other currents
    follow SPICE's device convention (collector current for bipolar transistors).
    """

    voltages: dict[str, float]
    currents: dict[str, float]


def _analysis_netlist(netlist: str, commands: list[str]) -> str:
    """Replace control blocks and the final .end with our operating-point commands."""
    lines: list[str] = []
    in_control = False
    for line in netlist.splitlines():
        directive = line.strip().lower().split(maxsplit=1)
        token = directive[0] if directive else ""
        if token == ".control":
            in_control = True
        elif token == ".endc":
            in_control = False
        elif not in_control:
            lines.append(line)
    while lines and not lines[-1].strip():
        lines.pop()
    if lines and lines[-1].strip().lower() == ".end":
        lines.pop()
    return "\n".join([*lines, ".control", *commands, ".endc", ".end", ""])


def _op_netlist(netlist: str) -> str:
    return _analysis_netlist(netlist, ["op", "print all"])


def _parse_op(output: str) -> OpResult:
    """Parse scalar name = value lines as emitted by ngspice's print all."""
    voltages: dict[str, float] = {}
    currents: dict[str, float] = {}
    for line in output.splitlines():
        match = re.fullmatch(
            r"\s*([^\s=]+)\s*=\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*",
            line,
        )
        if match:
            name, value = match.groups()
            name = name.lower()
            device = re.fullmatch(r"@(.+)\[(i|id|ic)\]", name)
            if device:
                currents[device[1]] = float(value)
            elif name.endswith("#branch"):
                element = name.removesuffix("#branch")
                currents[element] = -float(value) if element.startswith("v") else float(value)
            elif not name.startswith("@"):
                voltages[name] = float(value)
    if not voltages:
        raise _error("No node voltages parsed", output)
    voltages["0"] = 0.0
    return OpResult(voltages, currents)


def _parse_voltages(output: str) -> dict[str, float]:
    """Return only node voltages, excluding saved device and branch currents."""
    return _parse_op(output).voltages


def _error(message: str, output: str) -> NgspiceError:
    return NgspiceError(f"{message}\n" + "\n".join(output.splitlines()[-20:]))


def _as_text(output: str | bytes | None) -> str:
    if isinstance(output, bytes):
        return output.decode(errors="replace")
    return output or ""


def _run(path: Path, timeout: float) -> str:
    try:
        result = subprocess.run(
            ["ngspice", "-b", str(path)],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise _error("ngspice executable not found", str(exc)) from exc
    except subprocess.TimeoutExpired as exc:
        output = _as_text(exc.stdout) + _as_text(exc.stderr)
        raise _error(f"ngspice timed out after {timeout} seconds", output) from exc
    output = result.stdout + result.stderr
    if result.returncode:
        raise _error(f"ngspice exited with status {result.returncode}", output)
    for line in output.splitlines():
        diagnostic = line.lstrip().lower()
        if diagnostic.startswith("error") or (
            diagnostic.startswith("warning") and "ignored" in diagnostic
        ):
            raise _error("ngspice reported invalid simulation output", output)
    return output


def run_op_full(netlist: str, timeout: float = 30) -> OpResult:
    """Return DC voltages and saved currents, including internal subcircuit devices.

    X instances have multiple terminals and no single scalar current in ngspice;
    savecurrents exposes their internal devices instead.
    """
    with TemporaryDirectory(prefix="benchagent-ngspice-") as directory:
        path = Path(directory) / "dut.cir"
        path.write_text(
            _analysis_netlist(netlist, ["op", "print all"]).replace(
                ".control\n", ".options savecurrents\n.control\n", 1
            )
        )
        return _parse_op(_run(path, timeout))


def run_op(netlist: str, timeout: float = 30) -> dict[str, float]:
    """Return lowercase node voltages in volts, including ground, from a DC analysis."""
    return run_op_full(netlist, timeout).voltages


def run_transient(
    netlist: str, node: str, t_stop: float, t_step: float, timeout: float = 30
) -> list[tuple[float, float]]:
    """Read adaptive (seconds, volts) samples from ngspice's two-column wrdata."""
    # Restrict interpolation to ordinary SPICE node-name characters.
    if not re.fullmatch(r"[a-zA-Z0-9_.:+-]+", node):
        raise ValueError("Unsupported waveform node name")
    with TemporaryDirectory(prefix="benchagent-ngspice-") as directory:
        path = Path(directory) / "dut.cir"
        data = Path(directory) / "waveform.txt"
        path.write_text(
            _analysis_netlist(
                netlist,
                [
                    f"tran {t_step:.17g} {t_stop:.17g}",
                    "set numdgt=15",
                    f"wrdata {data} v({node})",
                ],
            )
        )
        output = _run(path, timeout)
        try:
            samples = [tuple(map(float, line.split())) for line in data.read_text().splitlines()]
            if not samples or any(len(row) != 2 for row in samples):
                raise ValueError("Expected two columns")
        except (OSError, ValueError) as exc:
            raise _error("No valid waveform parsed", output) from exc
        return [(row[0], row[1]) for row in samples]
