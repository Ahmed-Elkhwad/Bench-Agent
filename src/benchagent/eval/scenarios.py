"""Scenario selection without reading ground truth."""

from pathlib import Path

from benchagent.circuits import list_circuits


def scenario_circuit(scenario_id: str) -> str:
    name = scenario_id.rsplit("-", 1)[0]
    if name not in list_circuits():
        raise ValueError(f"Unknown scenario circuit: {name}")
    return name


def load_scenario_ids(scenarios_dir: Path, subset_path: Path | None = None) -> list[str]:
    available = {
        path.name
        for path in Path(scenarios_dir).iterdir()
        if path.is_dir() and (path / "dut.cir").is_file()
    }
    ids = sorted(available)
    if subset_path is not None:
        ids = [
            line.split("#", 1)[0].strip()
            for line in Path(subset_path).read_text(encoding="utf-8").splitlines()
        ]
        ids = [item for item in ids if item]
        unknown = set(ids) - available
        if unknown:
            raise ValueError(f"Unknown scenario ids: {', '.join(sorted(unknown))}")
    if not ids:
        raise ValueError("No scenario directories found")
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate scenario ids")
    for item in ids:
        scenario_circuit(item)
    return ids
