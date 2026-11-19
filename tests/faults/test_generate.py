"""End-to-end determinism, truth, stratification and CLI overwrite checks."""

import json
from collections import Counter

import pytest

from benchagent.circuits import load_circuit
from benchagent.cli import main
from benchagent.faults import Fault, catalog, inject
from benchagent.faults.generate import generate, probes_match
from benchagent.instruments.ngspice import NgspiceError


def tree(path):
    return {str(p.relative_to(path)): p.read_bytes() for p in path.rglob("*") if p.is_file()}


@pytest.mark.ngspice
def test_generate_twice_byte_identical_and_suite_requirements(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    paths = generate(0, 12, first)
    generate(0, 12, second)
    assert tree(first) == tree(second)
    assert len(paths) == 60
    truths = [json.loads((path / "truth.json").read_text()) for path in paths]
    assert sum(t["dc_visible"] for t in truths) >= 45
    assert {t["fault"]["type"] for t in truths} == {
        "none",
        "open",
        "short",
        "wrong_value",
        "swapped",
    }
    index = json.loads((first / "index.json").read_text())
    assert index["seed"] == 0
    assert index["generator_version"] == 1
    assert index["failed_catalog_faults"] == []
    assert [t["scenario_id"] for t in truths] == [r["scenario_id"] for r in index["scenarios"]]
    for truth, path in zip(truths, paths, strict=True):
        circuit = load_circuit(truth["circuit"])
        fault = Fault(**truth["fault"])
        assert (path / "dut.cir").read_text() == inject(circuit.netlist, fault)
        assert not any(key in (path / "dut.cir").read_text() for key in truth)
        assert truth["dc_visible"] == (not probes_match(truth["dut"], truth["expected"]))
        assert set(truth["dut"]) == set(circuit.probe_nodes)
        assert truth["fault"] not in truth["indistinguishable_from"]
    for name in {t["circuit"] for t in truths}:
        entries = [t for t in truths if t["circuit"] == name]
        assert sum(t["fault"]["type"] == "none" for t in entries) == 1
        assert len({json.dumps(t["fault"], sort_keys=True) for t in entries}) == 12
        available = Counter(f.type for f in catalog(load_circuit(name)))
        used = Counter()
        # Stratification determines counts; the final shuffle determines IDs.
        while sum(used.values()) < 11:
            for kind in sorted(available):
                if used[kind] < available[kind] and sum(used.values()) < 11:
                    used[kind] += 1
        assert Counter(t["fault"]["type"] for t in entries if t["fault"]["type"] != "none") == used
    rc_none = next(
        t for t in truths if t["circuit"] == "rc_filter" and t["fault"]["type"] == "none"
    )
    assert any(
        f["component"] == "C1" and f["type"] == "wrong_value"
        for f in rc_none["indistinguishable_from"]
    )


def test_visibility_threshold():
    assert probes_match({"out": 50e-6}, {"out": 0})
    assert probes_match({"out": 5.04}, {"out": 5})
    assert not probes_match({"out": 5.06}, {"out": 5})
    assert not probes_match({"out": 0.011}, {"out": 0})


def test_failed_catalog_fault_is_logged_and_excluded(tmp_path, monkeypatch, caplog):
    import benchagent.faults.generate as module

    monkeypatch.setattr(module, "list_circuits", lambda: ["divider"])
    calls = []

    def simulate(netlist, circuit):
        calls.append(netlist)
        if "ROPEN_1" in netlist:
            raise NgspiceError("synthetic simulation failure")
        return {"in": 5.0, "out": 2.5}

    monkeypatch.setattr(module, "simulate_probes", simulate)
    paths = generate(0, 3, tmp_path)
    assert len(calls) == 1 + len(catalog(load_circuit("divider")))
    assert len(paths) == 3
    index = json.loads((tmp_path / "index.json").read_text())
    assert len(index["failed_catalog_faults"]) == 4
    assert "synthetic simulation failure" in caplog.text
    for path in paths:
        assert json.loads((path / "truth.json").read_text())["fault"]["type"] != "open"


def test_cli_overwrite_requires_force(tmp_path, monkeypatch, capsys):
    sentinel = tmp_path / "keep"
    sentinel.write_text("keep me")
    args = ["gen-scenarios", "--seed", "0", "--out", str(tmp_path)]
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
    assert sentinel.read_text() == "keep me"

    def fake_generate(seed, per_circuit, out_dir):
        assert not sentinel.exists()
        out_dir.mkdir(exist_ok=True)
        (out_dir / "index.json").write_text('{"failed_catalog_faults": []}')
        return []

    monkeypatch.setattr("benchagent.cli.generate", fake_generate)
    assert main([*args, "--force"]) == 0
    assert "Catalog simulation failures: 0" in capsys.readouterr().out


@pytest.mark.parametrize("count", [0, -1])
def test_invalid_counts(tmp_path, count):
    with pytest.raises(ValueError, match="at least 1"):
        generate(0, count, tmp_path)


def test_scenario_ids_do_not_encode_fault_type(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "benchagent.faults.generate.simulate_probes", lambda netlist, circuit: circuit.expected
    )
    paths = generate(0, 12, tmp_path)
    truths = [json.loads((path / "truth.json").read_text()) for path in paths]
    healthy_ids = [t["scenario_id"] for t in truths if t["fault"]["type"] == "none"]
    assert any(not scenario_id.endswith("-000") for scenario_id in healthy_ids)
    assert len({scenario_id.rsplit("-", 1)[1] for scenario_id in healthy_ids}) > 1
    type_orders = {
        tuple(t["fault"]["type"] for t in truths if t["circuit"] == name)
        for name in {t["circuit"] for t in truths}
    }
    assert len(type_orders) > 1
