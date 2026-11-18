"""Offline runner and parser tests based on captured ngspice output."""

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from benchagent.instruments.ngspice import (
    NgspiceError,
    _op_netlist,
    _parse_op,
    _parse_voltages,
    run_op,
)

FIXTURE = Path(__file__).parent / "fixtures" / "divider_op.txt"


def test_parse_real_output():
    assert _parse_voltages(FIXTURE.read_text()) == {"in": 5.0, "out": 2.5, "0": 0.0}


def test_parse_case_and_numeric_formats():
    assert _parse_voltages("OUT = -4.54545e-01\nIN = +5\nsmall = .001\nV1#BRANCH = -1e-3") == {
        "out": -0.454545,
        "in": 5.0,
        "small": 0.001,
        "0": 0.0,
    }


def test_replace_existing_controls():
    netlist = "* title\nV1 in 0 5\n.CONTROL\nquit\n.ENDC\n.control\ntran 1 2\n.endc\n.END\n"
    assert _op_netlist(netlist) == "* title\nV1 in 0 5\n.control\nop\nprint all\n.endc\n.end\n"


def test_run_op_uses_temp_netlist():
    paths = []

    def run(command, **kwargs):
        assert command[:2] == ["ngspice", "-b"]
        path = Path(command[2])
        paths.append(path)
        assert path.read_text() == _op_netlist("* title\n.end").replace(
            ".control\n", ".options savecurrents\n.control\n"
        )
        assert kwargs == {"capture_output": True, "text": True, "timeout": 7, "check": False}
        return subprocess.CompletedProcess(command, 0, FIXTURE.read_text(), "")

    with patch("benchagent.instruments.ngspice.subprocess.run", side_effect=run):
        assert run_op("* title\n.end", timeout=7)["out"] == 2.5
    assert not paths[0].exists()


@pytest.mark.parametrize(
    ("effect", "message"),
    [
        (FileNotFoundError("missing"), "executable not found"),
        (subprocess.TimeoutExpired("ngspice", 1, output=b"partial output"), "partial output"),
    ],
)
def test_process_errors(effect, message):
    with patch("benchagent.instruments.ngspice.subprocess.run", side_effect=effect):
        with pytest.raises(NgspiceError, match=message):
            run_op("* title\n.end")


@pytest.mark.parametrize("returncode, output", [(1, "bad circuit"), (0, "v1#branch = 1e-3")])
def test_failed_or_empty_simulation(returncode, output):
    result = subprocess.CompletedProcess([], returncode, "", output)
    with patch("benchagent.instruments.ngspice.subprocess.run", return_value=result):
        with pytest.raises(NgspiceError, match=output):
            run_op("* title\n.end")


def test_ignored_resistor_with_zero_exit_status():
    output = FIXTURE.with_name("divider_ignored_line.txt").read_text()
    result = subprocess.CompletedProcess([], 0, output, "")
    with patch("benchagent.instruments.ngspice.subprocess.run", return_value=result):
        with pytest.raises(NgspiceError, match="r2 out 0.*ignored"):
            run_op("* title\n.end")


@pytest.mark.parametrize("diagnostic", ["Error: invalid circuit", "  eRrOr: invalid circuit"])
@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_error_line_with_zero_exit_status(diagnostic, stream):
    output = FIXTURE.read_text()
    streams = {"stdout": output, "stderr": ""}
    streams[stream] += "\n" + diagnostic
    result = subprocess.CompletedProcess([], 0, **streams)
    with patch("benchagent.instruments.ngspice.subprocess.run", return_value=result):
        with pytest.raises(NgspiceError, match="invalid circuit"):
            run_op("* title\n.end")


def test_ignored_warning_is_case_insensitive():
    result = subprocess.CompletedProcess(
        [], 0, FIXTURE.read_text(), "\n  wArNiNg: invalid instance, IGNORED!\n"
    )
    with patch("benchagent.instruments.ngspice.subprocess.run", return_value=result):
        with pytest.raises(NgspiceError, match="IGNORED"):
            run_op("* title\n.end")


def test_benign_notes_and_warnings_are_allowed():
    output = FIXTURE.read_text() + "\nNote: Noed!\nWarning: benign notice\nNote: ignored\n"
    result = subprocess.CompletedProcess([], 0, output, "")
    with patch("benchagent.instruments.ngspice.subprocess.run", return_value=result):
        assert run_op("* title\n.end") == {"in": 5.0, "out": 2.5, "0": 0.0}


def test_error_output_is_limited_to_tail():
    with pytest.raises(NgspiceError) as exc:
        _parse_voltages("\n".join(f"line {i}" for i in range(30)))
    assert "line 9\n" not in str(exc.value)
    assert "line 10\n" in str(exc.value)
    assert str(exc.value).endswith("line 29")


def test_parse_real_saved_currents():
    output = FIXTURE.with_name("led_driver_op_full.txt").read_text()
    result = _parse_op(output)
    assert result.currents["d1"] == pytest.approx(0.01348374)
    assert result.currents["q1"] == pytest.approx(0.01348374)
    assert result.currents["v1"] == pytest.approx(0.0134837)
    assert result.currents["rb"] == pytest.approx(0.0005480155)
    assert set(result.voltages) == {"0", "anode", "base", "col", "ctl", "vcc"}
    assert _parse_voltages(output) == result.voltages


def test_parse_capacitor_and_reverse_currents():
    result = _parse_op("OUT = 2\n@C1[I] = 0\n@R1[I] = -1e-3\nV1#BRANCH = 1e-3")
    assert result.currents == {"c1": 0.0, "r1": -0.001, "v1": -0.001}
    assert result.voltages == {"out": 2.0, "0": 0.0}
