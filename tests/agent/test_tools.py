"""Tool-set contracts, validation and bounded measurement responses."""

import json
from types import SimpleNamespace

import pytest

from benchagent.agent.loop import run_agent
from benchagent.agent.tools import AgentTools, tools_for
from benchagent.circuits import load_circuit
from benchagent.config import RunConfig
from benchagent.instruments.base import Bench
from benchagent.instruments.sim import exposed_elements, sim_bench
from benchagent.instruments.waveform import resample
from benchagent.llm.base import ChatResponse, ToolCall


def call(name, **args):
    return ToolCall("1", name, json.dumps(args))


@pytest.mark.parametrize("tool_set,n", [("dc", 3), ("scope", 4), ("full", 5)])
def test_sets_and_trace(tmp_path, tool_set, n):
    assert len(tools_for(tool_set)) == n
    counts = []

    def chat(messages, tools):
        counts.append(len(tools))
        return ChatResponse(
            "",
            None,
            [call("submit_diagnosis", component="", fault_type="none", explanation="healthy")],
            0,
            0,
            0,
            {},
        )

    trace = run_agent(
        SimpleNamespace(chat=chat),
        Bench(meter=None, scope=object()),
        "reference",
        RunConfig("unused", "fake"),
        "v2",
        tool_set=tool_set,
        out_dir=tmp_path,
    )
    assert counts == [n]
    assert trace.tool_set == tool_set


@pytest.mark.parametrize("tool_set", ["scope", "full"])
def test_missing_scope_before_backend(tool_set):
    with pytest.raises(ValueError, match="requires bench.scope"):
        run_agent(None, Bench(meter=None), "ref", RunConfig("unused", "fake"), tool_set=tool_set)


def test_interpolation_and_tool_counts():
    points = [(0, 0), (0.25, 1), (1, 2)]
    samples = resample(points, 1)
    assert len(samples) == 21
    assert samples[0] == [0, 0] and samples[-1] == [1, 2]
    assert samples[2] == [0.1, 0.4]
    assert samples[10] == [0.5, 1.333]
    bench = Bench(
        meter=SimpleNamespace(measure_current=lambda element: 0.002),
        scope=SimpleNamespace(capture_waveform=lambda **kw: points),
    )
    tools = AgentTools(bench, "reference", "full")
    outcome = tools.execute(call("capture_waveform", node="out", t_stop=1, t_step=0.1))
    assert outcome.measurements == 1
    assert outcome.result == {"node": "out", "samples": samples, "final_volts": 2}
    assert tools.execute(call("measure_current", element="R1")).measurements == 1
    assert (
        "Unknown tool"
        in AgentTools(bench, "ref").execute(call("measure_current", element="R1")).result["error"]
    )


@pytest.mark.parametrize("value", ["0.1", True, False, -1, 0, float("inf"), float("nan")])
@pytest.mark.parametrize("argument", ["t_stop", "t_step"])
def test_bad_numeric_arguments(value, argument):
    tools = AgentTools(Bench(meter=None, scope=object()), "ref", "scope")
    args = {"node": "out", "t_stop": 0.01, "t_step": 0.00001, argument: value}
    outcome = tools.execute(call("capture_waveform", **args))
    assert "finite positive numbers" in outcome.result["error"]
    assert outcome.measurements == 0


def test_backend_limits_return_as_errors():
    def capture(**kw):
        raise ValueError("Waveform requests may not exceed 10,000 time steps")

    tools = AgentTools(
        Bench(meter=None, scope=SimpleNamespace(capture_waveform=capture)), "ref", "scope"
    )
    outcome = tools.execute(call("capture_waveform", node="out", t_stop=1e6, t_step=1e-9))
    assert "10,000" in outcome.result["error"]
    assert outcome.measurements == 0


def test_unknown_elements_exclude_instances_and_helpers():
    circuit = load_circuit("opamp_noninv")
    bench = sim_bench(circuit.netlist, probe_elements=exposed_elements(circuit.netlist))
    tools = AgentTools(bench, circuit.netlist, "full")
    result = tools.execute(call("measure_current", element="X1")).result
    assert "Unknown element" in result["error"]
    assert result["valid_elements"]
    assert not any(name.startswith(("x", "ropen_", "rshort_")) for name in result["valid_elements"])
