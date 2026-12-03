"""Evaluation cache, isolation and trace diagnostics with offline backends."""

import builtins
import json
from dataclasses import replace
from pathlib import Path

import pytest

from benchagent.agent import loop
from benchagent.config import RunConfig
from benchagent.eval import runner
from benchagent.eval.scenarios import load_scenario_ids
from benchagent.instruments.base import Bench
from benchagent.llm.base import ChatResponse, LLMError, ToolCall


class Backend:
    def __init__(self, config):
        self.calls = 0
        self.closed = False

    def chat(self, messages, tools):
        self.calls += 1
        assert "indistinguishable_from" not in json.dumps(messages)
        return ChatResponse(
            '{"name": "submit_diagnosis"}',
            None,
            [
                ToolCall(
                    "1",
                    "submit_diagnosis",
                    json.dumps({"fault_type": "none", "component": "", "explanation": "healthy"}),
                )
            ],
            10,
            20,
            2.0,
            {},
        )

    def close(self):
        self.closed = True


@pytest.fixture
def setup(tmp_path, monkeypatch):
    scenarios = tmp_path / "scenarios"
    ids = ["divider-000", "divider-001"]
    for item in ids:
        path = scenarios / item
        path.mkdir(parents=True)
        (path / "dut.cir").write_text(item)
        (path / "truth.json").write_text(
            json.dumps(
                {
                    "circuit": "divider",
                    "fault": {"type": "none", "component": ""},
                    "dc_visible": False,
                }
            )
        )
    monkeypatch.setattr(runner, "sim_bench", lambda *a, **kw: Bench(meter=None))
    monkeypatch.setattr(
        runner, "visibility", lambda truth, *a: {"visible": truth["dc_visible"], "equivalents": []}
    )
    monkeypatch.chdir(tmp_path)
    backends = []

    def factory(config):
        backend = Backend(config)
        backends.append(backend)
        return backend

    def info(config, **kw):
        return {"model_digest": "abc", "context_length": 16384}

    args = dict(
        config=RunConfig("http://unused/v1", "test"),
        scenarios_dir=scenarios,
        ids=ids,
        prompt_version="v1",
        tool_set="dc",
        out_dir=tmp_path / "out",
        cache_dir=tmp_path / "cache",
        backend_factory=factory,
        server_info_fn=info,
    )
    return args, backends


def test_resume_and_diagnostics(setup):
    args, backends = setup
    first = runner.run_eval(**args)
    assert len(first) == 2 and not any(r.cached for r in first)
    assert all(r.text_tool_calls == r.real_tool_calls == 1 for r in first)
    assert all(r.llm_s == 2 and r.tok_per_s == 10 for r in first)
    assert json.loads(Path(first[0].trace_path).read_text())["tool_set"] == "dc"
    assert backends[0].closed
    second = runner.run_eval(**args)
    assert len(backends) == 1 and all(r.cached for r in second)
    assert (args["out_dir"] / "runs.csv").is_file()
    assert "abc" in (args["out_dir"] / "summary.md").read_text()


def test_limit_counts_only_new_and_rerun(setup):
    args, backends = setup
    assert len(runner.run_eval(**args, limit=1)) == 1
    rows = runner.run_eval(**args, limit=1)
    assert [r.cached for r in rows] == [True, False]
    rows = runner.run_eval(**args, rerun=True)
    assert not any(r.cached for r in rows)
    assert len(backends) == 3


def test_repeat_is_independent(setup):
    args, backends = setup
    runner.run_eval(**args)
    rows = runner.run_eval(**args, repeat=1)
    assert len(backends) == 2 and not any(r.cached for r in rows)


def test_llm_error_not_cached(setup):
    args, backends = setup

    class Broken(Backend):
        def chat(self, messages, tools):
            raise LLMError("offline")

    args["backend_factory"] = Broken
    assert all(r.status == "llm_error" for r in runner.run_eval(**args))
    assert not list(args["cache_dir"].glob("*.json"))
    args["backend_factory"] = lambda config: Backend(config)
    assert all(not r.cached for r in runner.run_eval(**args))


def test_truth_read_only_after_return(setup, monkeypatch):
    args, _ = setup
    returned = False
    reads = []
    original_run = loop.run_agent
    original_open, original_path_open = builtins.open, Path.open

    def run(*a, **kw):
        nonlocal returned
        returned = False
        result = original_run(*a, **kw)
        returned = True
        return result

    def guard(path):
        if Path(path).name == "truth.json":
            assert returned
            reads.append(path)

    def guarded_open(path, *a, **kw):
        guard(path)
        return original_open(path, *a, **kw)

    def guarded_path_open(path, *a, **kw):
        guard(path)
        return original_path_open(path, *a, **kw)

    monkeypatch.setattr(loop, "run_agent", run)
    monkeypatch.setattr(builtins, "open", guarded_open)
    monkeypatch.setattr(Path, "open", guarded_path_open)
    runner.run_eval(**args)
    assert len(reads) == 2


def test_invalid_selection_and_unreachable_fail_before_backend(setup):
    args, backends = setup
    subset = args["out_dir"].parent / "subset.txt"
    subset.write_text("divider-000\nmissing-123\n")
    with pytest.raises(ValueError, match="Unknown scenario ids"):
        load_scenario_ids(args["scenarios_dir"], subset)
    args["ids"] = ["missing-123"]
    with pytest.raises(ValueError):
        runner.run_eval(**args)
    args["ids"] = ["divider-000"]

    def unreachable(config):
        raise ValueError("Cannot reach the model server")

    args["server_info_fn"] = unreachable
    with pytest.raises(ValueError, match="Cannot reach"):
        runner.run_eval(**args)
    assert not backends


def test_subset_order_comments(setup):
    args, _ = setup
    subset = args["out_dir"].parent / "subset.txt"
    subset.write_text("# header\ndivider-001 # note\n\ndivider-000\n")
    assert load_scenario_ids(args["scenarios_dir"], subset) == list(reversed(args["ids"]))


@pytest.mark.parametrize(
    "change",
    [
        "config",
        "scenario_id",
        "dut",
        "reference",
        "prompt_sha",
        "prompt_version",
        "tool_set",
        "schemas",
        "repeat",
        "digest",
        "reminder",
        "limit",
    ],
)
def test_cache_key_inputs(setup, monkeypatch, change):
    args, _ = setup
    values = dict(
        config=args["config"],
        scenario_id="divider-000",
        dut=b"dut",
        circuit="divider",
        prompt_version="v1",
        prompt_sha="sha",
        tool_set="dc",
        digest="abc",
        repeat=0,
    )
    original = runner.cache_key(**values)
    if change == "config":
        values[change] = replace(values[change], seed=1)
    elif change == "reference":
        values["circuit"] = "regulator"
    elif change == "schemas":
        monkeypatch.setattr(runner, "tools_for", lambda name: [])
    elif change == "reminder":
        monkeypatch.setattr(loop, "REMINDER", "changed")
    elif change == "limit":
        monkeypatch.setattr(loop, "TEXT_REPLY_LIMIT", 3)
    elif change == "tool_set":
        values[change] = "scope"
    elif change == "repeat":
        values[change] = 1
    elif change == "dut":
        values[change] = b"other"
    else:
        values[change] = "changed"
    assert runner.cache_key(**values) != original


def test_identical_dut_does_not_share_truth(setup):
    args, backends = setup
    scenarios = args["scenarios_dir"]
    (scenarios / "divider-001" / "dut.cir").write_text("divider-000")
    (scenarios / "divider-001" / "truth.json").write_text(
        json.dumps(
            {
                "circuit": "divider",
                "fault": {"type": "short", "component": "R1"},
                "dc_visible": True,
            }
        )
    )
    rows = runner.run_eval(**args)
    assert [r.cached for r in rows] == [False, False]
    assert [(r.true_type, r.exact) for r in rows] == [("none", True), ("short", False)]


@pytest.mark.parametrize("tool_set", ["scope", "full"])
def test_new_tools_in_runner(setup, monkeypatch, tool_set):
    from types import SimpleNamespace

    args, _ = setup
    monkeypatch.setattr(
        runner,
        "sim_bench",
        lambda *a, **kw: Bench(
            meter=SimpleNamespace(measure_voltage=lambda n: 2.5, measure_current=lambda e: 0.001),
            scope=SimpleNamespace(capture_waveform=lambda **kw: [(0, 0), (0.01, 2.5)]),
        ),
    )

    class Measuring(Backend):
        def chat(self, messages, tools):
            if not self.calls:
                self.calls += 1
                names = {tool["function"]["name"] for tool in tools}
                assert "capture_waveform" in names
                calls = [
                    ToolCall("v", "measure_voltage", '{"node":"out"}'),
                    ToolCall(
                        "w", "capture_waveform", '{"node":"out","t_stop":0.01,"t_step":0.00001}'
                    ),
                ]
                if tool_set == "full":
                    calls.append(ToolCall("i", "measure_current", '{"element":"R1"}'))
                return ChatResponse("", None, calls, 0, 0, 0, {})
            return super().chat(messages, tools)

    args.update(tool_set=tool_set, prompt_version="v2", backend_factory=Measuring)
    rows = runner.run_eval(**args, limit=1)
    row = rows[0]
    assert (row.n_voltage, row.n_waveform, row.n_current) == (1, 1, int(tool_set == "full"))
    assert row.measurements == 2 + int(tool_set == "full")
    assert row.baseline_meas_tools == (7 if tool_set == "full" else 4)
    assert row.correct_tool_aware is True
