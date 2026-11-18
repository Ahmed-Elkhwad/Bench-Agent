"""Run ngspice in batch mode and parse DC operating-point voltages."""

import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


class NgspiceError(RuntimeError):
    """An operating-point simulation could not produce node voltages."""


def _op_netlist(netlist: str) -> str:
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
    return "\n".join([*lines, ".control", "op", "print all", ".endc", ".end", ""])


def _parse_voltages(output: str) -> dict[str, float]:
    """Parse scalar name = value lines as emitted by ngspice's print all."""
    voltages: dict[str, float] = {}
    for line in output.splitlines():
        match = re.fullmatch(
            r"\s*([^\s=]+)\s*=\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*",
            line,
        )
        if match:
            name, value = match.groups()
            if "#branch" not in name.lower():
                voltages[name.lower()] = float(value)
    if not voltages:
        raise _error("No node voltages parsed", output)
    voltages["0"] = 0.0
    return voltages


def _error(message: str, output: str) -> NgspiceError:
    return NgspiceError(f"{message}\n" + "\n".join(output.splitlines()[-20:]))


def _as_text(output: str | bytes | None) -> str:
    if isinstance(output, bytes):
        return output.decode(errors="replace")
    return output or ""


def run_op(netlist: str, timeout: float = 30) -> dict[str, float]:
    """Return lowercase node voltages in volts, including ground, from a DC analysis."""
    with TemporaryDirectory(prefix="benchagent-ngspice-") as directory:
        path = Path(directory) / "dut.cir"
        path.write_text(_op_netlist(netlist))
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
    return _parse_voltages(output)
