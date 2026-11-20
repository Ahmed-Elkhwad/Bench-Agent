"""Serializable run records and JSON trace persistence."""

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from benchagent.llm.base import ToolCall


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass
class Step:
    content: str = ""
    reasoning: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_results: list[dict] = field(default_factory=list)
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_s: float = 0.0
    error: str | None = None


@dataclass
class Trace:
    prompt_version: str
    system_prompt: str
    config: dict
    reference_netlist: str
    tool_set: str = "dc"
    dut_netlist_path: str | None = None
    dut_netlist_sha256: str | None = None
    run_id: str = field(default_factory=lambda: uuid4().hex)
    started_at: str = field(default_factory=utc_now)
    ended_at: str | None = None
    steps: list[Step] = field(default_factory=list)
    status: str = "max_steps"
    diagnosis: dict | None = None
    totals: dict = field(default_factory=dict)
    trace_path: str | None = None


def save_trace(trace: Trace, dir: str | Path) -> Path:
    """Save one run; sanitize model names such as qwen3:8b or provider/model."""
    directory = Path(dir)
    directory.mkdir(parents=True, exist_ok=True)
    timestamp = (
        datetime.fromisoformat(trace.started_at).astimezone(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    )
    model = re.sub(r"[^A-Za-z0-9_.-]", "_", trace.config["model"]) or "model"
    path = directory / f"{timestamp}_{model}_{trace.run_id[:8]}.json"
    trace.trace_path = str(path)
    path.write_text(
        json.dumps(asdict(trace), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return path
