"""ICD-10 coding conventions as pure functions.

Adapted from prakashkmb12-afk/ClinCode ``retrieval/rules.py`` (M3) —
"the file that makes ClinCode a coding system rather than a search box".
Documented in docs/coding_rules.md; every rule has a unit test with real
codes, because a retriever that proposes two Excludes1 codes together is
not a ranking problem, it is a billing error.
"""

from __future__ import annotations

import re

from libs.clincode_domain.hierarchy import Hierarchy, normalise

LATERALITY = {
    "right": "right",
    "left": "left",
    "bilateral": "bilateral",
    "rt": "right",
    "lt": "left",
    "both": "bilateral",
}

ENCOUNTER = {
    "initial": "A",
    "subsequent": "D",
    "sequela": "S",
    "follow-up": "D",
    "follow up": "D",
}

ACUITY = {"acute", "chronic", "acute on chronic", "acute-on-chronic"}


def detect_modifiers(text: str) -> dict:
    """Laterality, encounter type and acuity read from mention + context.

    Hints for ranking, never inventions: a code is only refined when the
    candidate's own description contains the hint.
    """
    cleaned = re.sub(r"[^a-z\- ]", " ", str(text).lower())
    collapsed = re.sub(r"\s+", " ", cleaned).strip()
    low = f" {collapsed} "
    found: dict = {"laterality": None, "encounter": None, "acuity": None}
    for word, value in LATERALITY.items():
        if f" {word} " in low:
            found["laterality"] = value
            break
    for word, value in ENCOUNTER.items():
        if f" {word} " in low:
            found["encounter"] = value
            break
    for word in sorted(ACUITY, key=len, reverse=True):
        if f" {word} " in low:
            found["acuity"] = word.replace("-", " ")
            break
    return found


def modifier_bonus(description: str, modifiers: dict) -> float:
    """Small additive bonus (max ~0.12) — breaks ties, never overturns ranking."""
    d = str(description).lower()
    bonus = 0.0
    if modifiers.get("laterality") and modifiers["laterality"] in d:
        bonus += 0.05
    if modifiers.get("acuity") and modifiers["acuity"] in d:
        bonus += 0.05
    if modifiers.get("encounter") and normalise(d)[-1:] == modifiers["encounter"]:
        bonus += 0.02
    return bonus


def order(candidate: dict) -> tuple:
    """Billability is a HARD constraint, not a penalty."""
    return (0 if candidate.get("billable", True) else 1, -candidate["score"])


def prefer_specific(candidates: list[dict], hierarchy: Hierarchy, margin: float = 0.03) -> list[dict]:
    """Demote (never delete) an ancestor when a descendant scores within margin."""
    out = sorted(candidates, key=lambda c: -c["score"])
    by_code = {normalise(c["code"]): c for c in out}
    for code, cand in by_code.items():
        for other in hierarchy.descendants(code):
            rival = by_code.get(other)
            if rival and rival["score"] >= cand["score"] - margin:
                cand["score"] -= 0.10
                cand.setdefault("notes", []).append(f"less specific than {other}")
                break
    return sorted(out, key=lambda c: -c["score"])


def demote_unbillable(candidates: list[dict], hierarchy: Hierarchy) -> list[dict]:
    out = []
    for c in candidates:
        billable = hierarchy.is_billable(c["code"])
        out.append(
            {
                **c,
                "billable": billable,
                "notes": [*c.get("notes", [])] + ([] if billable else ["not billable"]),
            }
        )
    return sorted(out, key=order)


def resolve_excludes1(candidates: list[dict], hierarchy: Hierarchy) -> list[dict]:
    """Walk best-first; a candidate conflicting with a kept one is removed
    and the reason recorded — silently reordering hides a real problem."""
    kept: list[dict] = []
    for cand in sorted(candidates, key=order):
        clash = next(
            (k for k in kept if hierarchy.conflicts(k["code"], cand["code"])),
            None,
        )
        if clash is None:
            kept.append(cand)
        else:
            cand.setdefault("notes", []).append(
                f"dropped: Excludes1 conflict with {clash['code']}"
            )
            cand["excluded_by"] = clash["code"]
    return kept


def apply_all(
    candidates: list[dict],
    hierarchy: Hierarchy,
    mention_text: str,
    context: str = "",
) -> tuple[list[dict], dict]:
    """Fixed order: modifiers -> specificity -> billability -> Excludes1.

    Returns survivors and dropped candidates so the console can show a
    coder WHY a plausible code is missing.
    """
    modifiers = detect_modifiers(f"{mention_text} {context}")
    scored = [
        {
            **c,
            "score": max(
                0.0,
                min(1.0, c["score"] + modifier_bonus(c.get("description", ""), modifiers)),
            ),
        }
        for c in candidates
    ]
    scored = prefer_specific(scored, hierarchy)
    scored = demote_unbillable(scored, hierarchy)
    kept = resolve_excludes1(scored, hierarchy)
    dropped = [c for c in scored if c not in kept]
    return kept, {"modifiers": modifiers, "dropped": dropped}
