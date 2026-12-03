"""Hand-calculated report metrics and paired comparisons."""

from dataclasses import replace

import pytest

from benchagent.eval.report import (
    Row,
    compare,
    mcnemar_exact,
    read_rows,
    rows_to_csv,
    summarize,
    wilson,
)


def row(item="divider-000", **kw):
    base = Row(
        item,
        "divider",
        "none",
        "",
        False,
        "diagnosed",
        "none",
        "",
        True,
        True,
        1,
        2,
        1,
        0,
        1,
        10,
        20,
        2.0,
        10.0,
        3.0,
        0,
        None,
        None,
        False,
        None,
    )
    return replace(base, **kw)


def test_csv_roundtrip(tmp_path):
    rows = [row(), row("divider-001", correct=False, true_component="R1, R2", context_length=4096)]
    path = tmp_path / "runs.csv"
    path.write_text(rows_to_csv(rows))
    assert read_rows(path) == rows


def test_summary():
    rows = [
        row(),
        row(
            "divider-001",
            correct=False,
            exact=False,
            measurements=8,
            status="no_diagnosis",
            real_tool_calls=0,
            tok_per_s=None,
        ),
    ]
    metrics = summarize(rows)["groups"]["Overall"]
    assert metrics["n"] == 2
    for key in ("scored acc.", "exact acc.", "diagnosed rate", "tool-call rate", "meas. ratio"):
        assert metrics[key] == 0.5
    assert metrics["mean meas."] == 4.5
    assert metrics["mean tok/s"] == 10
    assert wilson(0, 10)[0] == pytest.approx(0, abs=1e-15)
    assert wilson(10, 10)[1] == pytest.approx(1)
    assert wilson(0, 0) is None


def test_mcnemar():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(6, 1) == mcnemar_exact(1, 6) == 0.125


def test_compare_csvs(tmp_path):
    a = [row("divider-000"), row("divider-001", exact=False), row("divider-002")]
    b = [row("divider-000", exact=False), row("divider-001"), row("divider-003")]
    for label, rows in (("a", a), ("b", b)):
        (tmp_path / f"{label}.csv").write_text(rows_to_csv(rows))
    result = compare(read_rows(tmp_path / "a.csv"), read_rows(tmp_path / "b.csv"))
    assert result["paired"] == 2
    assert result["a_only"] == result["b_only"] == 1
    assert result["fixed"] == ["divider-001"]
    assert result["broke"] == ["divider-000"]
    assert result["a_mean_measurements"] == 1


def test_tool_aware_metrics_and_paired_hidden_group():
    rows = [
        row(
            "divider-000",
            correct_tool_aware=True,
            baseline_meas_tools=7,
            n_voltage=1,
            n_waveform=2,
            n_current=3,
            measurements=6,
        ),
        row(
            "divider-001",
            correct=True,
            correct_tool_aware=False,
            dc_visible=True,
            baseline_meas_tools=7,
            measurements=100,
        ),
    ]
    summary = summarize(rows)
    overall = summary["groups"]["Overall"]
    assert overall["tool-aware acc."] == 0.5
    assert overall["meas. ratio"] == 106 / 4
    assert overall["tool-aware meas. ratio vs DC"] == 6 / 2
    assert overall["meas. ratio vs tools"] == 6 / 7
    assert overall["mean waveform"] == 1
    assert summary["groups"]["Hidden under DC"]["n"] == 1
    result = compare(
        rows, [replace(r, correct_tool_aware=True) for r in rows], "correct_tool_aware"
    )
    assert result["b_only"] == 1
    assert result["hidden_under_dc"]["both_right"] == 1


def test_read_legacy_dc_csv(tmp_path):
    import csv
    import io

    data = list(csv.reader(io.StringIO(rows_to_csv([row()]))))
    path = tmp_path / "old.csv"
    with path.open("w", newline="") as handle:
        csv.writer(handle).writerows(record[:25] for record in data)
    parsed = read_rows(path)[0]
    assert parsed.correct_tool_aware == parsed.correct
    assert parsed.baseline_meas_tools == parsed.baseline_measurements
    assert parsed.n_voltage == parsed.measurements
    assert parsed.n_waveform == parsed.n_current == 0
