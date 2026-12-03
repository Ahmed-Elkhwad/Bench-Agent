"""Runtime signatures preserve the frozen DC exam and refine it with more tools."""

import csv
import json
from pathlib import Path

import pytest

from benchagent import cli
from benchagent.circuits import load_circuit
from benchagent.eval import visibility as view
from benchagent.eval.scoring import score, score_tool_aware
from benchagent.faults import catalog


def test_directional_tolerances():
    assert view.signatures_match({"v:a": 0.009, "i:r1": 0.9e-6}, {"v:a": 0, "i:r1": 0})
    assert not view.signatures_match({"i:r1": 1.1e-6}, {"i:r1": 0})
    assert view.signatures_match({"v:a": 100}, {"v:a": 101.01})
    assert not view.signatures_match({"v:a": 101.01}, {"v:a": 100})
    assert not view.signatures_match({"v:a": 0}, {})


@pytest.mark.ngspice
def test_all60_dc_equivalence_and_scoring(tmp_path):
    paths = sorted(Path("scenarios/generated").glob("*/truth.json"))
    assert len(paths) == 60
    for path in paths:
        truth = json.loads(path.read_text())
        dut = path.with_name("dut.cir").read_text()
        result = view.visibility(truth, dut, "dc", tmp_path)
        assert result["visible"] == truth["dc_visible"], path
        assert result["equivalents"] == truth["indistinguishable_from"], path
        diagnoses = [None, {"fault_type": "none"}] + [
            {"fault_type": f.type, "component": f.component}
            for f in catalog(load_circuit(truth["circuit"]))
        ]
        for diagnosis in diagnoses:
            assert score_tool_aware(diagnosis, truth, "dc", **result) == score(diagnosis, truth)


@pytest.mark.ngspice
def test_dc_baseline_matches_week2(tmp_path):
    cli._baseline(Path("scenarios/generated"), tmp_path)
    with (tmp_path / "baseline.csv").open() as handle:
        actual = list(csv.DictReader(handle))
    with Path("docs/results/week2/baseline.csv").open() as handle:
        expected = list(csv.DictReader(handle))
    for a, b in zip(actual, expected, strict=True):
        assert {k: a[k] for k in b if k != "wall_s"} == {
            k: v for k, v in b.items() if k != "wall_s"
        }


def test_cache_covers_dut_tools_reference_and_window(tmp_path, monkeypatch):
    calls = []

    def observe(netlist, circuit, tools):
        calls.append((netlist, tools))
        return {"v:out": 0}

    monkeypatch.setattr(view, "observe", observe)
    monkeypatch.setattr(view, "reference", lambda *a: {"v:out": 0})
    monkeypatch.setattr(view, "dictionary", lambda *a: ())
    truth = {"circuit": "divider", "fault": {"type": "none"}}
    view.visibility(truth, "dut", "scope", tmp_path)
    view.visibility(truth, "dut", "scope", tmp_path)
    assert len(calls) == 1
    view.visibility(truth, "changed dut", "scope", tmp_path)
    view.visibility(truth, "dut", "full", tmp_path)
    monkeypatch.setattr(view, "T_STOP", 0.02)
    view.visibility(truth, "dut", "scope", tmp_path)
    assert len(calls) == 4
