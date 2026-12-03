"""Agent and CLI behavior with a scripted backend; no network or simulator."""

import hashlib
import json
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

import pytest

from benchagent import cli
from benchagent.agent.loop import REMINDER, run_agent
from benchagent.agent.tools import TOOLS
from benchagent.agent.trace import save_trace
from benchagent.circuits import load_reference
from benchagent.config import RunConfig
from benchagent.instruments.base import Bench, Meter
from benchagent.instruments.sim import UnknownNodeError
from benchagent.llm.base import ChatResponse, LLMBackend, LLMError, ToolCall

REFERENCE = load_reference("divider")
DUT = REFERENCE.replace("R2 out 0 10k", "R2 out 0 1k")
DIAGNOSIS = {
    "component": "R2",
    "fault_type": "wrong_value",
    "explanation": "out is 0.4545 V rather than the expected 2.5 V.",
}


class FakeBackend(LLMBackend):
    def __init__(self, *replies: ChatResponse | LLMError) -> None:
        self.replies = iter(replies)
        self.requests: list[list[dict]] = []

    def chat(self, messages: list[dict], tools: list[dict]) -> ChatResponse:
        assert tools == TOOLS
        self.requests.append(deepcopy(messages))
        reply = next(self.replies)
        if isinstance(reply, LLMError):
            raise reply
        return reply


class FakeMeter(Meter):
    def __init__(self) -> None:
        self.measured: list[str] = []

    def measure_voltage(self, node: str) -> float:
        self.measured.append(node)
        if node.lower() != "out":
            raise UnknownNodeError(node, ["0", "in", "out"])
        return 0.4545

    def measure_current(self, element: str) -> float:
        raise AssertionError("Unexpected current measurement")


def call(name: str, args: dict | None = None, id: str = "call_1") -> ToolCall:
    return ToolCall(id, name, json.dumps(args or {}))


def reply(*calls: ToolCall, content: str = "") -> ChatResponse:
    return ChatResponse(content, "Compare voltages.", list(calls), 10, 5, 0.25, {})


def diagnose() -> ChatResponse:
    return reply(call("submit_diagnosis", DIAGNOSIS, "diagnosis"))


@pytest.fixture
def setup_run(tmp_path):
    meter = FakeMeter()
    config = RunConfig("http://unused.invalid/v1", "fake/model:8b")
    dut_path = tmp_path / "dut.cir"
    dut_path.write_text(DUT)

    def run(backend, **kwargs):
        return run_agent(
            backend,
            Bench(meter=meter),
            REFERENCE,
            config,
            dut_path=dut_path,
            out_dir=tmp_path / "traces",
            **kwargs,
        )

    return run, meter, config, dut_path


def test_happy_path_and_conversation(setup_run):
    run, meter, _, _ = setup_run
    backend = FakeBackend(
        reply(call("get_netlist", id="reference")),
        reply(call("measure_voltage", {"node": "out"}, "voltage")),
        diagnose(),
    )
    trace = run(backend)
    assert trace.status == "diagnosed"
    assert trace.diagnosis == DIAGNOSIS
    assert meter.measured == ["out"]
    assert trace.totals["steps"] == 3
    assert trace.totals["measurements"] == 1
    assert trace.totals["prompt_tokens"] == 30
    assert trace.totals["completion_tokens"] == 15
    assert trace.totals["wall_s"] >= 0
    assert trace.steps[0].reasoning == "Compare voltages."
    assert trace.steps[0].latency_s == 0.25
    initial = backend.requests[0]
    assert [message["role"] for message in initial] == ["system", "user"]
    assert initial[0]["content"] == trace.system_prompt
    assert initial[1]["content"] == "Diagnose this board."
    assert REFERENCE in trace.system_prompt
    assert DUT not in trace.system_prompt
    conversation = backend.requests[2]
    assert [message["role"] for message in conversation] == [
        "system",
        "user",
        "assistant",
        "tool",
        "assistant",
        "tool",
    ]
    assert conversation[2]["tool_calls"][0] == {
        "id": "reference",
        "type": "function",
        "function": {"name": "get_netlist", "arguments": "{}"},
    }
    assert conversation[3]["tool_call_id"] == "reference"
    assert json.loads(conversation[3]["content"]) == REFERENCE
    assert DUT not in json.dumps(conversation)
    assert json.loads(conversation[5]["content"]) == {"node": "out", "volts": 0.4545}


@pytest.mark.parametrize(
    "bad_call,expected",
    [
        (ToolCall("bad", "measure_voltage", "{broken"), "JSONDecodeError"),
        (call("unknown"), "Unknown tool"),
        (ToolCall("bad", "get_netlist", "[]"), "Expected exactly"),
        (call("measure_voltage", {"node": 1}), "must be strings"),
        (call("measure_voltage"), "Expected exactly"),
        (call("get_netlist", {"dut": "please"}), "Expected exactly"),
        (call("submit_diagnosis", {**DIAGNOSIS, "fault_type": "invalid"}), "fault_type"),
    ],
)
def test_bad_tools_return_errors_and_continue(setup_run, bad_call, expected):
    run, _, _, _ = setup_run
    backend = FakeBackend(reply(bad_call), diagnose())
    trace = run(backend)
    assert trace.status == "diagnosed"
    result = trace.steps[0].tool_results[0]["result"]
    assert expected in result["error"]
    assert json.loads(backend.requests[1][-1]["content"]) == result
    assert backend.requests[1][-1]["tool_call_id"] == bad_call.id


def test_unknown_node_returns_valid_nodes(setup_run):
    run, _, _, _ = setup_run
    backend = FakeBackend(reply(call("measure_voltage", {"node": "missing"})), diagnose())
    trace = run(backend)
    result = trace.steps[0].tool_results[0]["result"]
    assert "Unknown node" in result["error"]
    assert result["valid_nodes"] == ["0", "in", "out"]
    assert trace.status == "diagnosed"
    assert trace.totals["measurements"] == 0


def test_max_steps(setup_run):
    run, _, config, _ = setup_run
    config.max_steps = 2
    trace = run(FakeBackend(reply(call("get_netlist")), reply(call("get_netlist"))))
    assert trace.status == "max_steps"
    assert trace.diagnosis is None
    assert trace.totals["steps"] == 2
    assert Path(trace.trace_path).exists()


def test_two_text_replies_and_reminder(setup_run):
    run, _, _, _ = setup_run
    backend = FakeBackend(reply(content="Thinking"), reply(content="Still thinking"))
    trace = run(backend)
    assert trace.status == "no_diagnosis"
    assert backend.requests[1][-1] == {"role": "user", "content": REMINDER}
    assert backend.requests[1][-2] == {"role": "assistant", "content": "Thinking"}
    assert trace.totals["steps"] == 2


def test_tool_call_resets_text_reply_counter(setup_run):
    run, _, _, _ = setup_run
    backend = FakeBackend(reply(), reply(call("get_netlist")), reply(), diagnose())
    trace = run(backend)
    assert trace.status == "diagnosed"
    assert trace.totals["steps"] == 4


def test_llm_error_is_recorded_and_saved(setup_run):
    run, _, _, _ = setup_run
    trace = run(FakeBackend(reply(call("get_netlist")), LLMError("HTTP 500: unavailable")))
    assert trace.status == "llm_error"
    assert trace.diagnosis is None
    assert trace.steps[-1].error == "HTTP 500: unavailable"
    saved = json.loads(Path(trace.trace_path).read_text())
    assert saved["status"] == "llm_error"
    assert saved["steps"][-1]["error"] == "HTTP 500: unavailable"


def test_trace_round_trip_provenance_and_no_api_key(setup_run, monkeypatch, tmp_path):
    run, _, config, dut_path = setup_run
    config.api_key_env = "BENCHAGENT_TEST_KEY"
    monkeypatch.setenv("BENCHAGENT_TEST_KEY", "secret-should-not-appear")
    trace = run(FakeBackend(diagnose()))
    text = Path(trace.trace_path).read_text()
    assert "secret-should-not-appear" not in text
    saved = json.loads(text)
    assert saved == asdict(trace)
    assert saved["dut_netlist_path"] == str(dut_path.resolve())
    assert saved["dut_netlist_sha256"] == hashlib.sha256(dut_path.read_bytes()).hexdigest()
    assert saved["reference_netlist"] == REFERENCE
    assert saved["started_at"].endswith("+00:00")
    assert saved["ended_at"] >= saved["started_at"]
    assert Path(trace.trace_path).name.endswith(f"_fake_model_8b_{trace.run_id[:8]}.json")
    assert save_trace(trace, tmp_path / "copy").exists()


def test_multiple_calls_are_ordered_and_stop_after_diagnosis(setup_run):
    run, meter, _, _ = setup_run
    backend = FakeBackend(
        reply(
            call("get_netlist", id="1"),
            call("measure_voltage", {"node": "out"}, "2"),
            call("submit_diagnosis", DIAGNOSIS, "3"),
            call("measure_voltage", {"node": "out"}, "4"),
            call("submit_diagnosis", {**DIAGNOSIS, "component": "R1"}, "5"),
        )
    )
    trace = run(backend)
    assert trace.diagnosis == DIAGNOSIS
    assert meter.measured == ["out"]
    results = trace.steps[0].tool_results
    assert [result["tool_call_id"] for result in results] == ["1", "2", "3", "4", "5"]
    assert results[3]["result"] == {"error": "Run already ended by submit_diagnosis"}


def test_cli_summary_and_trace(monkeypatch, tmp_path, capsys):
    backend = FakeBackend(reply(call("measure_voltage", {"node": "out"})), diagnose())
    monkeypatch.setattr(cli, "OpenAICompatBackend", lambda config: backend)
    supplied_netlists = []
    meter = FakeMeter()

    def make_bench(netlist, *, probe_nodes, probe_elements, supply):
        assert probe_elements == ("v1", "r1", "r2")
        assert supply == "V1"
        assert probe_nodes == ("in", "out")
        supplied_netlists.append(netlist)
        return Bench(meter=meter)

    monkeypatch.setattr(cli, "sim_bench", make_bench)
    dut_path = tmp_path / "dut.cir"
    dut_path.write_text(DUT)
    out_dir = tmp_path / "results"
    assert (
        cli.main(
            [
                "run",
                "--config",
                "configs/ollama-qwen3-8b.toml",
                "--circuit",
                "divider",
                "--dut",
                str(dut_path),
                "--out",
                str(out_dir),
            ]
        )
        == 0
    )
    assert supplied_netlists == [DUT]
    summary = capsys.readouterr().out
    assert "Status: diagnosed" in summary
    assert "Steps: 2 | Measurements: 1" in summary
    assert "Tokens: 20 prompt, 10 completion" in summary
    assert "Time:" in summary and "Trace:" in summary
    assert len(list(out_dir.glob("*.json"))) == 1


def test_cli_llm_error_exit_and_saved_trace(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "OpenAICompatBackend", lambda config: FakeBackend(LLMError("offline")))
    dut_path = tmp_path / "dut.cir"
    dut_path.write_text(DUT)
    assert (
        cli.main(
            [
                "run",
                "--config",
                "configs/ollama-qwen3-8b.toml",
                "--circuit",
                "divider",
                "--dut",
                str(dut_path),
                "--out",
                str(tmp_path / "results"),
            ]
        )
        == 1
    )
    assert "Status: llm_error" in capsys.readouterr().out
    saved = json.loads(next((tmp_path / "results").glob("*.json")).read_text())
    assert saved["status"] == "llm_error"


def test_unknown_tool_set_rejected_before_llm():
    from benchagent.agent.loop import run_agent
    from benchagent.config import RunConfig
    from benchagent.instruments.base import Bench

    with pytest.raises(ValueError, match="Unknown tool set"):
        run_agent(
            None, Bench(meter=None), "reference", RunConfig("unused", "test"), tool_set="unknown"
        )
