"""Pure DC diagnosis scoring against stored scenario truth."""

import re

# R targets also have letter-only names (RL, RB, RF, RG, RLED).
_REFS = re.compile(r"\b(?:[A-Za-z]+\d+|R[A-Za-z]+)\b", re.IGNORECASE)


def _refs(component: str) -> set[str]:
    return {ref.upper() for ref in _REFS.findall(component)}


def _matches(diagnosis: dict, fault: dict) -> bool:
    if diagnosis.get("fault_type") != fault["type"]:
        return False
    predicted = _refs(diagnosis.get("component", ""))
    actual = _refs(fault["component"])
    if fault["type"] == "swapped":
        actual |= _refs(fault["detail"]["with"])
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
    return any(
        _matches(diagnosis, fault)
        for fault in [truth["fault"], *truth.get("indistinguishable_from", [])]
    )
