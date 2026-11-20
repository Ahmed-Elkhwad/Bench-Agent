"""Typed evaluation rows, CSV serialization and pure statistical reports."""

import csv
import io
import math
from collections import Counter
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from statistics import mean

from benchagent.eval.server_info import CONTEXT_WARNING


@dataclass
class Row:
    scenario_id: str
    circuit: str
    true_type: str
    true_component: str
    dc_visible: bool
    status: str
    predicted_type: str
    predicted_component: str
    correct: bool
    exact: bool
    measurements: int
    baseline_measurements: int
    real_tool_calls: int
    text_tool_calls: int
    steps: int
    prompt_tokens: int
    completion_tokens: int
    llm_s: float
    tok_per_s: float | None
    wall_s: float
    repeat: int
    model_digest: str | None
    context_length: int | None
    cached: bool
    trace_path: str | None


def rows_to_csv(rows: list[Row]) -> str:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=[f.name for f in fields(Row)])
    writer.writeheader()
    writer.writerows(asdict(row) for row in rows)
    return output.getvalue()


def read_rows(path: Path) -> list[Row]:
    with Path(path).open(newline="", encoding="utf-8") as source:
        records = list(csv.DictReader(source))
    rows = []
    for record in records:
        values = {}
        for f in fields(Row):
            value = record[f.name]
            if value == "" and f.type in (int | None, float | None, str | None):
                values[f.name] = None
            elif f.type is bool:
                if value not in ("True", "False"):
                    raise ValueError(f"Invalid boolean in {f.name}: {value}")
                values[f.name] = value == "True"
            elif f.type in (int, int | None):
                values[f.name] = int(value)
            elif f.type in (float, float | None):
                values[f.name] = float(value)
            else:
                values[f.name] = value
        rows.append(Row(**values))
    return rows


def wilson(k: int, n: int) -> tuple[float, float] | None:
    if n == 0:
        return None
    z = 1.959963984540054
    p = k / n
    denominator = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denominator
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denominator
    return max(0.0, center - margin), min(1.0, center + margin)


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(b, c) + 1)) / 2**n)


def _metrics(rows: list[Row]) -> dict:
    n = len(rows)
    correct = [r for r in rows if r.correct]
    denominator = sum(r.baseline_measurements for r in correct)
    speeds = [r.tok_per_s for r in rows if r.tok_per_s is not None]
    return {
        "n": n,
        "scored acc.": mean(r.correct for r in rows) if n else None,
        "exact acc.": mean(r.exact for r in rows) if n else None,
        "tool-call rate": mean(r.real_tool_calls >= 1 for r in rows) if n else None,
        "diagnosed rate": mean(r.status == "diagnosed" for r in rows) if n else None,
        "mean meas.": mean(r.measurements for r in rows) if n else None,
        "mean baseline meas.": mean(r.baseline_measurements for r in rows) if n else None,
        "meas. ratio": sum(r.measurements for r in correct) / denominator if denominator else None,
        "mean completion tokens": mean(r.completion_tokens for r in rows) if n else None,
        "mean tok/s": mean(speeds) if speeds else None,
        "mean wall s": mean(r.wall_s for r in rows) if n else None,
    }


def summarize(rows: list[Row]) -> dict:
    groups = {
        "Overall": rows,
        "DC-visible": [r for r in rows if r.dc_visible],
        "Non-DC-visible": [r for r in rows if not r.dc_visible],
    }
    for attr in ("circuit", "true_type"):
        for value in sorted({getattr(r, attr) for r in rows}):
            groups[f"{attr}: {value}"] = [r for r in rows if getattr(r, attr) == value]
    return {
        "groups": {label: _metrics(group) for label, group in groups.items()},
        "statuses": dict(Counter(r.status for r in rows)),
        "scored_interval": wilson(sum(r.correct for r in rows), len(rows)),
        "exact_interval": wilson(sum(r.exact for r in rows), len(rows)),
    }


def summary_markdown(summary: dict, meta: dict) -> str:
    lines = ["# Evaluation summary", ""]
    lines.extend(f"- {key}: {value}" for key, value in meta.items())
    groups = summary["groups"]
    columns = list(groups["Overall"])
    lines += [
        "",
        "| Group | " + " | ".join(columns) + " |",
        "| --- | " + " | ".join("---" for _ in columns) + " |",
    ]
    for label, metrics in groups.items():
        values = ["n/a" if v is None else f"{v:.4g}" for v in metrics.values()]
        lines.append(f"| {label} | " + " | ".join(values) + " |")
    lines += ["", "Rates and accuracies are fractions (0–1).", "", "Status counts:"]
    for status in ("diagnosed", "no_diagnosis", "max_steps", "llm_error"):
        lines.append(f"- {status}: {summary['statuses'].get(status, 0)}")
    for name in ("scored", "exact"):
        interval = summary[f"{name}_interval"]
        text = f"[{interval[0]:.1%}, {interval[1]:.1%}]" if interval else "n/a"
        lines.append(f"- {name} accuracy Wilson 95% interval: {text}")
    contexts = meta.get("context_length", [])
    if not isinstance(contexts, list):
        contexts = [contexts]
    for context in contexts:
        if isinstance(context, (int, float)) and context < 16384:
            lines += ["", CONTEXT_WARNING.format(context=context)]
    return "\n".join(lines) + "\n"


def compare(rows_a: list[Row], rows_b: list[Row], metric: str = "exact") -> dict:
    if metric not in ("correct", "exact", "correct_tool_aware"):
        raise ValueError(f"Unknown metric: {metric}")
    a = {r.scenario_id: r for r in rows_a}
    b = {r.scenario_id: r for r in rows_b}
    if len(a) != len(rows_a) or len(b) != len(rows_b):
        raise ValueError("Duplicate scenario ids in comparison")
    ids = sorted(a.keys() & b.keys())
    if any(not hasattr(r, metric) for r in (*rows_a, *rows_b)):
        raise ValueError(f"Metric {metric} is unavailable in these results")
    fixed, broke = [], []
    counts = {"both_right": 0, "a_only": 0, "b_only": 0, "both_wrong": 0}
    for item in ids:
        x, y = bool(getattr(a[item], metric)), bool(getattr(b[item], metric))
        counts["both_right" if x and y else "a_only" if x else "b_only" if y else "both_wrong"] += 1
        if y and not x:
            fixed.append(item)
        if x and not y:
            broke.append(item)
    result = {
        "metric": metric,
        "paired": len(ids),
        **counts,
        "fixed": fixed,
        "broke": broke,
        "mcnemar_p": mcnemar_exact(counts["a_only"], counts["b_only"]),
    }
    for label, records in (("a", a), ("b", b)):
        for attr in ("measurements", "completion_tokens"):
            result[f"{label}_mean_{attr}"] = (
                mean(getattr(records[i], attr) for i in ids) if ids else None
            )
    return result
