"""Bounded, hand-written tool-calling loop."""

import hashlib
import json
from dataclasses import asdict
from importlib.resources import files
from pathlib import Path
from time import perf_counter

from benchagent.agent.tools import AgentTools, tools_for
from benchagent.agent.trace import Step, Trace, save_trace, utc_now
from benchagent.config import RunConfig
from benchagent.instruments.base import Bench
from benchagent.llm.base import LLMBackend, LLMError

TEXT_REPLY_LIMIT = 2

REMINDER = "Use a tool, or call submit_diagnosis if you are done."


def run_agent(
    backend: LLMBackend,
    bench: Bench,
    reference_netlist: str,
    config: RunConfig,
    prompt_version: str = "v1",
    *,
    tool_set: str = "dc",
    dut_path: str | Path | None = None,
    out_dir: str | Path = "traces",
) -> Trace:
    """Diagnose through the supplied bench and save a trace, including on LLM failure."""
    schemas = tools_for(tool_set)
    agent_tools = AgentTools(bench, reference_netlist, tool_set)
    if not prompt_version.isalnum():
        raise ValueError("prompt_version must be alphanumeric")
    prompt = (
        files("benchagent.agent")
        .joinpath(f"prompts/system_{prompt_version}.txt")
        .read_text(encoding="utf-8")
    )
    system_prompt = f"{prompt.rstrip()}\n\nReference netlist:\n{reference_netlist}"
    trace = Trace(prompt_version, system_prompt, asdict(config), reference_netlist)
    trace.tool_set = tool_set
    if dut_path is not None:
        path = Path(dut_path).resolve()
        trace.dut_netlist_path = str(path)
        trace.dut_netlist_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": "Diagnose this board."},
    ]
    text_replies = 0
    measurements = 0
    counts = {"measure_voltage": 0, "capture_waveform": 0, "measure_current": 0}
    started = perf_counter()
    for _ in range(config.max_steps):
        call_started = perf_counter()
        try:
            reply = backend.chat(messages, schemas)
        except LLMError as exc:
            trace.steps.append(Step(error=str(exc), latency_s=perf_counter() - call_started))
            trace.status = "llm_error"
            break
        step = Step(
            content=reply.content,
            reasoning=reply.reasoning,
            tool_calls=reply.tool_calls,
            prompt_tokens=reply.prompt_tokens,
            completion_tokens=reply.completion_tokens,
            latency_s=reply.latency_s,
        )
        trace.steps.append(step)
        assistant = {"role": "assistant", "content": reply.content}
        if reply.tool_calls:
            assistant["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {"name": call.name, "arguments": call.arguments_json},
                }
                for call in reply.tool_calls
            ]
        messages.append(assistant)
        for call in reply.tool_calls:
            if trace.diagnosis is not None:
                result = {"error": "Run already ended by submit_diagnosis"}
            else:
                outcome = agent_tools.execute(call)
                result = outcome.result
                measurements += outcome.measurements
                if call.name in counts:
                    counts[call.name] += outcome.measurements
                if outcome.diagnosis is not None:
                    trace.diagnosis = outcome.diagnosis
                    trace.status = "diagnosed"
            step.tool_results.append({"tool_call_id": call.id, "name": call.name, "result": result})
            messages.append(
                {"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)}
            )
        if trace.diagnosis is not None:
            break
        if reply.tool_calls:
            text_replies = 0
        else:
            text_replies += 1
            if text_replies == TEXT_REPLY_LIMIT:
                trace.status = "no_diagnosis"
                break
            messages.append({"role": "user", "content": REMINDER})
    trace.ended_at = utc_now()
    trace.totals = {
        "steps": len(trace.steps),
        "measurements": measurements,
        "n_voltage": counts["measure_voltage"],
        "n_waveform": counts["capture_waveform"],
        "n_current": counts["measure_current"],
        "prompt_tokens": sum(step.prompt_tokens or 0 for step in trace.steps),
        "completion_tokens": sum(step.completion_tokens or 0 for step in trace.steps),
        "wall_s": perf_counter() - started,
    }
    save_trace(trace, out_dir)
    return trace
