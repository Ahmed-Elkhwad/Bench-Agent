"""Pure DC diagnosis scoring against stored scenario truth."""

import re
from functools import cache

from benchagent.circuits import load_circuit

_WORDS = re.compile(r"\b[A-Za-z]+\d*\b")


@cache
def _letter_only_refs(circuit_name: str) -> frozenset[str]:
    """Targets without digits (RL, RB, RLED, ...), so prose like "resistor" is not a ref."""
    targets = load_circuit(circuit_name).fault_targets
    return frozenset(ref.upper() for ref in targets if not any(c.isdigit() for c in ref))


def _refs(component: str, letter_only: frozenset[str]) -> set[str]:
    words = {word.upper() for word in _WORDS.findall(component)}
    return {word for word in words if word[-1].isdigit() or word in letter_only}


def _matches(diagnosis: dict, fault: dict, letter_only: frozenset[str]) -> bool:
    if diagnosis.get("fault_type") != fault["type"]:
        return False
    predicted = _refs(diagnosis.get("component", ""), letter_only)
    actual = _refs(fault["component"], letter_only)
    if fault["type"] == "swapped":
        actual |= _refs(fault["detail"]["with"], letter_only)
        return bool(predicted) and predicted <= actual
    return bool(predicted) and predicted == actual


def score(diagnosis: dict | None, truth: dict) -> bool:
    """Accept stored DC equivalents, but never a false alarm on a healthy board.

    Equivalence is intentionally directional: use the stored list without
    re-simulating or reversing the generator's tolerance comparison.
    """
    if diagnosis is None:
        return False
    if truth["fault"]["type"] == "none":
        return diagnosis.get("fault_type") == "none"
    if diagnosis.get("fault_type") == "none" and truth.get("dc_visible") is False:
        return True
    letter_only = _letter_only_refs(truth["circuit"])
    return any(
        _matches(diagnosis, fault, letter_only)
        for fault in [truth["fault"], *truth.get("indistinguishable_from", [])]
    )


def exact_match(diagnosis: dict | None, truth: dict) -> bool:
    """Match only the injected label, ignoring DC visibility and equivalents."""
    if diagnosis is None:
        return False
    if truth["fault"]["type"] == "none":
        return diagnosis.get("fault_type") == "none"
    return _matches(diagnosis, truth["fault"], _letter_only_refs(truth["circuit"]))


def score_tool_aware(
    diagnosis: dict | None, truth: dict, tool_set: str, visible: bool, equivalents: list[dict]
) -> bool:
    """Apply D-014 using runtime visibility and equivalents for the available tools."""
    from benchagent.agent.tools import tools_for

    tools_for(tool_set)
    return score(diagnosis, {**truth, "dc_visible": visible, "indistinguishable_from": equivalents})
