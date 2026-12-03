"""Resumable evaluation with isolated agent inputs and content-addressed rows."""

import hashlib
import json
import os
import re
import subprocess
from collections.abc import Callable
from dataclasses import asdict, replace
from importlib.resources import files
from pathlib import Path

from benchagent.agent import loop
from benchagent.agent.tools import tools_for
from benchagent.agent.trace import utc_now
from benchagent.circuits import load_circuit
from benchagent.config import RunConfig
from benchagent.eval.report import Row, rows_to_csv, summarize, summary_markdown
from benchagent.eval.scenarios import load_scenario_ids, scenario_circuit
from benchagent.eval.scoring import exact_match, score, score_tool_aware
from benchagent.eval.server_info import ollama_info
from benchagent.eval.visibility import measurement_count, visibility
from benchagent.instruments.sim import exposed_elements, sim_bench
from benchagent.llm.base import LLMBackend

CACHE_VERSION = 2
TEXT_TOOL_CALL = re.compile(
    r'"name"\s*:\s*"(get_netlist|measure_voltage|submit_diagnosis|measure_current|capture_waveform)"'
)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def cache_key(
    config: RunConfig,
    scenario_id: str,
    dut: bytes,
    circuit: str,
    prompt_version: str,
    prompt_sha: str,
    tool_set: str,
    digest: str | None,
    repeat: int,
) -> str:
    resources = files("benchagent.circuits")
    return _sha(
        _canonical(
            {
                # Different scenarios can share a DUT (rc_filter-001/-007) but not a truth.
                "scenario_id": scenario_id,
                "dut": _sha(dut),
                "reference": {
                    suffix: _sha(resources.joinpath(f"{circuit}.{suffix}").read_bytes())
                    for suffix in ("cir", "toml")
                },
                "config": asdict(config),
                "model_digest": digest,
                "prompt_version": prompt_version,
                "prompt_sha256": prompt_sha,
                "tool_set": tool_set,
                "tool_schemas_sha256": _sha(_canonical(tools_for(tool_set))),
                "reminder": loop.REMINDER,
                "text_reply_limit": loop.TEXT_REPLY_LIMIT,
                "repeat": repeat,
                "cache_version": CACHE_VERSION,
            }
        )
    )


def _git_sha() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def run_eval(
    config: RunConfig,
    scenarios_dir: Path,
    ids: list[str],
    prompt_version: str,
    tool_set: str,
    out_dir: Path,
    cache_dir: Path,
    backend_factory: Callable[[RunConfig], LLMBackend],
    repeat: int = 0,
    rerun: bool = False,
    limit: int | None = None,
    server_info_fn: Callable[..., dict] = ollama_info,
    *,
    subset_path: Path | None = None,
) -> list[Row]:
    tools_for(tool_set)
    if repeat < 0 or (limit is not None and limit < 1):
        raise ValueError("repeat must be non-negative and limit must be positive")
    if not prompt_version.isalnum():
        raise ValueError("prompt_version must be alphanumeric")
    scenarios_dir, out_dir, cache_dir = map(Path, (scenarios_dir, out_dir, cache_dir))
    available = set(load_scenario_ids(scenarios_dir))
    if not ids or len(ids) != len(set(ids)) or set(ids) - available:
        raise ValueError("Empty, duplicate or unknown scenario ids")
    for item in ids:
        scenario_circuit(item)
    prompt_sha = _sha(
        files("benchagent.agent").joinpath(f"prompts/system_{prompt_version}.txt").read_bytes()
    )
    info = server_info_fn(config)
    digest = info.get("model_digest")
    context = None
    checked_context = False
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)
    rows: list[Row] = []
    new_runs = 0
    backend = None

    def write_reports() -> str:
        meta = {
            "date": utc_now(),
            "git sha": _git_sha(),
            "config": asdict(config),
            "model_digest": digest,
            "context_length": sorted(
                {r.context_length for r in rows if r.context_length is not None}
            )
            or [None],
            "prompt version": prompt_version,
            "prompt sha256": prompt_sha,
            "tool set": tool_set,
            "repeat": repeat,
            "scenario dir": str(scenarios_dir),
            "subset file": str(subset_path) if subset_path else None,
            "scenario count": len(ids),
            "completed count": len(rows),
        }
        markdown = summary_markdown(summarize(rows), meta)
        (out_dir / "runs.csv").write_text(rows_to_csv(rows), encoding="utf-8")
        (out_dir / "summary.md").write_text(markdown, encoding="utf-8")
        return markdown

    try:
        for index, item in enumerate(ids, 1):
            path = scenarios_dir / item
            dut = (path / "dut.cir").read_bytes()
            name = scenario_circuit(item)
            key = cache_key(
                config, item, dut, name, prompt_version, prompt_sha, tool_set, digest, repeat
            )
            cached_path = cache_dir / f"{key}.json"
            if not rerun and cached_path.is_file():
                row = replace(
                    Row(**json.loads(cached_path.read_text(encoding="utf-8"))), cached=True
                )
                print(f"[{index}/{len(ids)}] {item} cached", flush=True)
            else:
                if limit is not None and new_runs >= limit:
                    continue
                circuit = load_circuit(name)
                if backend is None:
                    backend = backend_factory(config)
                bench = sim_bench(
                    dut.decode(),
                    probe_nodes=circuit.probe_nodes,
                    probe_elements=exposed_elements(circuit.netlist),
                    supply=circuit.supply,
                )
                trace = loop.run_agent(
                    backend,
                    bench,
                    circuit.netlist,
                    config,
                    prompt_version,
                    tool_set=tool_set,
                    dut_path=path / "dut.cir",
                    out_dir=Path("traces"),
                )
                # Never open truth until the agent has finished.
                truth = json.loads((path / "truth.json").read_text(encoding="utf-8"))
                if not checked_context:
                    context = server_info_fn(config, after_run=True).get("context_length")
                    checked_context = True
                view = visibility(truth, dut.decode(), tool_set, cache_dir / "visibility")
                totals = trace.totals
                llm_s = sum(step.latency_s for step in trace.steps)
                prediction = trace.diagnosis or {}
                row = Row(
                    item,
                    name,
                    truth["fault"]["type"],
                    truth["fault"]["component"],
                    truth["dc_visible"],
                    trace.status,
                    prediction.get("fault_type", ""),
                    prediction.get("component", ""),
                    score(trace.diagnosis, truth),
                    exact_match(trace.diagnosis, truth),
                    totals["measurements"],
                    len(circuit.probe_nodes),
                    sum(len(s.tool_calls) for s in trace.steps),
                    sum(bool(TEXT_TOOL_CALL.search(s.content)) for s in trace.steps),
                    totals["steps"],
                    totals["prompt_tokens"],
                    totals["completion_tokens"],
                    llm_s,
                    totals["completion_tokens"] / llm_s if llm_s else None,
                    totals["wall_s"],
                    repeat,
                    digest,
                    context,
                    False,
                    trace.trace_path,
                    n_voltage=totals["n_voltage"],
                    n_waveform=totals["n_waveform"],
                    n_current=totals["n_current"],
                    correct_tool_aware=score_tool_aware(trace.diagnosis, truth, tool_set, **view),
                    visible_with_tools=view["visible"],
                    baseline_meas_tools=measurement_count(circuit, tool_set),
                )
                new_runs += 1
                if row.status != "llm_error":
                    temporary = cached_path.with_suffix(".json.tmp")
                    temporary.write_text(json.dumps(asdict(row), indent=2), encoding="utf-8")
                    os.replace(temporary, cached_path)
                print(
                    f"[{index}/{len(ids)}] {item} "
                    f"{'correct' if row.correct else 'incorrect'} "
                    f"{row.measurements} meas {row.wall_s:.0f} s",
                    flush=True,
                )
            rows.append(row)
            write_reports()
    finally:
        if backend is not None and callable(getattr(backend, "close", None)):
            backend.close()
    print(write_reports())
    return rows
