"""Stored DC equivalence, component parsing, and healthy-board scoring."""

import pytest

from benchagent.eval.scoring import score


def fault(kind="open", component="R1", **detail):
    return {"type": kind, "component": component, "detail": detail}


def truth(actual=None, visible=True, equivalents=(), circuit="regulator"):
    return {
        "circuit": circuit,
        "fault": actual or fault(),
        "dc_visible": visible,
        "indistinguishable_from": list(equivalents),
    }


@pytest.mark.parametrize(
    "component,correct",
    [
        ("R1", True),
        ("r1", True),
        ("R1 (pin 0)", True),
        ("R2", False),
        ("", False),
        ("R1 and R2", False),
        ("R10", False),
    ],
)
def test_exact_type_and_component(component, correct):
    assert score({"fault_type": "open", "component": component}, truth()) is correct


@pytest.mark.parametrize(
    "component,circuit",
    [
        ("RL", "regulator"),
        ("rb", "led_driver"),
        ("RLED", "led_driver"),
        ("RF", "opamp_noninv"),
        ("RG", "opamp_noninv"),
        ("DZ1", "regulator"),
        ("Q1", "regulator"),
    ],
)
def test_all_circuit_component_names(component, circuit):
    answer = truth(fault(component=component.upper()), circuit=circuit)
    assert score({"fault_type": "open", "component": component.lower()}, answer)


@pytest.mark.parametrize(
    "component,correct",
    [
        ("resistor R1", True),
        ("R1 (resistor)", True),
        ("R1 is reading low", True),
        ("the load resistor RL", False),
        ("R1 or RL", False),
        ("V1", False),
    ],
)
def test_prose_words_are_not_refs(component, correct):
    assert score({"fault_type": "open", "component": component}, truth()) is correct


@pytest.mark.parametrize(
    "component,correct",
    [
        ("R1", True),
        ("R1 and RL", True),
        ("RL/R1", True),
        ("rl", True),
        ("", False),
        ("R1 R2", False),
        ("R2", False),
    ],
)
@pytest.mark.parametrize("equivalent", [False, True])
def test_swap_subset(component, correct, equivalent):
    swap = fault("swapped", "R1", with_="RL")
    swap["detail"] = {"with": "RL"}
    answer = truth(equivalents=[swap]) if equivalent else truth(swap)
    assert score({"fault_type": "swapped", "component": component}, answer) is correct


def test_equivalent_ignores_detail_and_does_not_recompute():
    answer = truth(equivalents=[fault("short", "Q1", pins=[0, 2])])
    assert score({"fault_type": "short", "component": "q1", "detail": {"pins": [1, 2]}}, answer)
    assert not score({"fault_type": "short", "component": "R1"}, answer)
    assert not score({"fault_type": "open", "component": "Q1"}, answer)


def test_none_and_missing_diagnosis():
    healthy = truth(fault("none", ""), visible=False, equivalents=[fault()])
    assert score({"fault_type": "none", "component": ""}, healthy)
    assert not score({"fault_type": "open", "component": "R1"}, healthy)
    assert not score(None, healthy)
    assert not score(None, truth())
    assert not score({}, truth())
    assert not score({"fault_type": "none"}, truth())
    assert score({"fault_type": "none"}, truth(visible=False))
    assert score({"fault_type": "open", "component": "R1"}, truth(visible=False))


def test_exact_match_injected_only():
    import json
    from pathlib import Path

    from benchagent.eval.scoring import exact_match

    for path in Path("scenarios/generated").glob("*/truth.json"):
        truth = json.loads(path.read_text())
        fault = truth["fault"]
        assert exact_match({"fault_type": fault["type"], "component": fault["component"]}, truth)
        if fault["type"] == "swapped":
            assert exact_match(
                {"fault_type": "swapped", "component": fault["detail"]["with"]}, truth
            )
        if fault["type"] != "none" and not truth["dc_visible"]:
            assert score({"fault_type": "none"}, truth)
            assert not exact_match({"fault_type": "none"}, truth)
    truth = json.loads(Path("scenarios/generated/divider-006/truth.json").read_text())
    diagnosis = {"fault_type": "short", "component": "R1"}
    assert score(diagnosis, truth)
    assert not exact_match(diagnosis, truth)


def test_tool_aware_hidden_fault_and_new_equivalents():
    from benchagent.eval.scoring import score_tool_aware

    truth = {
        "circuit": "rc_filter",
        "fault": {"type": "open", "component": "C1"},
        "dc_visible": False,
        "indistinguishable_from": [{"type": "wrong_value", "component": "R1"}],
    }
    none = {"fault_type": "none"}
    old_equivalent = {"fault_type": "wrong_value", "component": "R1"}
    assert score(none, truth) and score(old_equivalent, truth)
    assert not score_tool_aware(none, truth, "scope", True, [])
    assert not score_tool_aware(old_equivalent, truth, "scope", True, [])
    assert score_tool_aware(none, truth, "scope", False, [])
    assert score_tool_aware({"fault_type": "open", "component": "C1"}, truth, "scope", True, [])
    healthy = {**truth, "fault": {"type": "none", "component": ""}}
    assert not score_tool_aware(
        old_equivalent, healthy, "full", False, [truth["indistinguishable_from"][0]]
    )
