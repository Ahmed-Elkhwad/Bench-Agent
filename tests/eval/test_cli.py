"""CLI scenario isolation and argument validation without network access."""

import builtins
import csv
import json
from pathlib import Path

import pytest

from benchagent import cli
from benchagent.instruments.base import Bench
from benchagent.llm.base import ChatResponse, LLMBackend, ToolCall


class FakeBackend(LLMBackend):
    def chat(self, messages, tools):
        assert "indistinguishable_from" not in json.dumps(messages)
        return ChatResponse(
            "",
            None,
            [
                ToolCall(
                    "1",
                    "submit_diagnosis",
                    json.dumps({"fault_type": "none", "component": "", "explanation": "healthy"}),
                )
            ],
            1,
            1,
            0.0,
            {},
        )


def test_scenario_truth_opened_only_after_agent_returns(tmp_path, monkeypatch, capsys):
    scenario = tmp_path / "divider-123"
    scenario.mkdir()
    (scenario / "dut.cir").write_text("opaque DUT")
    (scenario / "truth.json").write_text(
        json.dumps({"fault": {"type": "none", "component": "", "detail": {}}})
    )
    returned = False
    reads = []
    real_open = builtins.open
    real_path_open = Path.open
    real_run = cli.run_agent

    def guard(file):
        if Path(file).name == "truth.json":
            assert returned, "truth read before run_agent returned"
            reads.append(file)

    def guarded_open(file, *a, **kw):
        guard(file)
        return real_open(file, *a, **kw)

    def guarded_path_open(path, *a, **kw):
        guard(path)
        return real_path_open(path, *a, **kw)

    def run(*a, **kw):
        nonlocal returned
        assert a[2].startswith("*"), "Agent must get the reference netlist"
        assert kw["dut_path"] == scenario / "dut.cir"
        result = real_run(*a, **kw)
        returned = True
        return result

    monkeypatch.setattr(builtins, "open", guarded_open)
    monkeypatch.setattr(Path, "open", guarded_path_open)
    monkeypatch.setattr(cli, "run_agent", run)
    monkeypatch.setattr(cli, "OpenAICompatBackend", lambda config: FakeBackend())
    monkeypatch.setattr(cli, "sim_bench", lambda *a, **kw: Bench(meter=None))
    assert (
        cli.main(
            [
                "run",
                "--config",
                "configs/ollama-qwen3-8b.toml",
                "--scenario",
                str(scenario),
                "--out",
                str(tmp_path / "traces"),
            ]
        )
        == 0
    )
    assert len(reads) == 1
    output = capsys.readouterr().out
    assert "Ground truth:" in output
    assert "Correct: yes" in output


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--circuit", "divider"],
        ["--dut", "x"],
        ["--scenario", "divider-000", "--circuit", "divider"],
        ["--scenario", "divider-000", "--dut", "x"],
        ["--scenario", "unknown-000"],
    ],
)
def test_invalid_run_forms(args):
    with pytest.raises(SystemExit) as exc:
        cli.main(["run", "--config", "configs/ollama-qwen3-8b.toml", *args])
    assert exc.value.code == 2


def test_baseline_cli_csv_and_summary(tmp_path, monkeypatch, capsys):
    scenarios = tmp_path / "scenarios"
    scenario = scenarios / "divider-000"
    scenario.mkdir(parents=True)
    (scenario / "dut.cir").write_text("opaque DUT")
    (scenario / "truth.json").write_text(
        json.dumps({"fault": {"type": "none", "component": "", "detail": {}}, "dc_visible": False})
    )

    def diagnose(name, netlist, tools):
        assert tools == "dc"
        assert name == "divider" and netlist == "opaque DUT"
        return {"fault_type": "none", "component": "", "measurements": 2}

    monkeypatch.setattr(cli, "diagnose", diagnose)
    monkeypatch.setattr(cli, "visibility", lambda *a: {"visible": False, "equivalents": []})
    out = tmp_path / "results"
    assert cli.main(["baseline", "--scenarios", str(scenarios), "--out", str(out)]) == 0
    with (out / "baseline.csv").open() as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 1
    assert rows[0]["correct"] == "True"
    assert rows[0]["measurements"] == "2"
    assert float(rows[0]["wall_s"]) >= 0
    output = capsys.readouterr().out
    for text in [
        "Overall: 1/1 (100.0%)",
        "circuit: divider",
        "true_type: none",
        "DC-visible: 0/0 (n/a)",
        "Non-DC-visible: 1/1 (100.0%)",
        "Total baseline wall time:",
    ]:
        assert text in output
