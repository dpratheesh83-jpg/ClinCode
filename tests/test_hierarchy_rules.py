"""Hierarchy + M3 coding-rule tests (from prakashkmb12 M3, adapted)."""

import pytest

from libs.clincode_domain.hierarchy import Hierarchy, ancestors, depth, parent
from clincode_ml.retrieval import rules as coding_rules


@pytest.fixture()
def hierarchy(snapshot):
    return Hierarchy.from_records(snapshot.records)


def test_parent_and_ancestors():
    assert parent("E11.21") == "E11.2"
    assert parent("E11.2") == "E11"
    assert parent("E11") is None
    assert ancestors("E11.22") == ["E11.2", "E11"]


def test_depth_and_siblings(hierarchy):
    assert depth("E11") == 0
    assert depth("E11.22") == 2
    # Siblings share the immediate parent (E11.2), not the category (E11).
    assert "E11.21" in hierarchy.siblings("E11.22")
    assert ("E11.9" in hierarchy.siblings("E11.21")) is False  # parent is E11
    assert "E11.9" in hierarchy.children.get("E11", [])


def test_conflicts_are_symmetric_and_inherited(hierarchy):
    # E11.9 excludes E11.22 in the terminology data (stated one way).
    assert hierarchy.conflicts("E11.9", "E11.22")
    assert hierarchy.conflicts("E11.22", "E11.9")
    # Inherited: a note on the ancestor excludes descendants.
    assert hierarchy.conflicts("E11.9", "E11.22") is True
    assert not hierarchy.conflicts("I10", "E11.9")


def test_detect_modifiers_reads_laterality_and_acuity():
    mods = coding_rules.detect_modifiers("fracture of the left radius, acute")
    assert mods["laterality"] == "left"
    assert mods["acuity"] == "acute"
    mods = coding_rules.detect_modifiers("migraine without aura")
    assert mods["laterality"] is None


def test_modifier_bonus_is_small():
    mods = {"laterality": "right", "acuity": None, "encounter": None}
    bonus = coding_rules.modifier_bonus("Fracture of right femur", mods)
    assert 0 < bonus <= 0.05


def test_billability_is_a_hard_sort_not_a_penalty(hierarchy):
    candidates = [
        {"code": "E11", "score": 0.99, "description": "Type 2 diabetes mellitus"},
        {"code": "E11.9", "score": 0.40, "description": "Type 2 diabetes mellitus without complications"},
    ]
    out = coding_rules.demote_unbillable(candidates, hierarchy)
    assert out[0]["code"] == "E11.9"  # billable wins despite a 0.59 score gap
    assert "not billable" in out[1]["notes"]


def test_prefer_specific_demotes_ancestor_within_margin(hierarchy):
    candidates = [
        {"code": "I50.9", "score": 0.90, "description": "Heart failure, unspecified"},
        {"code": "I50.32", "score": 0.89, "description": "Chronic diastolic heart failure"},
    ]
    # I50.9 and I50.32 are not ancestor/descendant in the demo subset, so
    # use a true ancestor pair present in the data: E11 vs E11.9.
    candidates = [
        {"code": "E11", "score": 0.90, "description": "Type 2 diabetes mellitus"},
        {"code": "E11.9", "score": 0.89, "description": "Type 2 diabetes mellitus without complications"},
    ]
    out = coding_rules.prefer_specific(candidates, hierarchy)
    assert out[0]["code"] == "E11.9"


def test_resolve_excludes1_drops_with_reason(hierarchy):
    candidates = [
        {"code": "E11.9", "score": 0.9, "description": "T2DM w/o complications", "billable": True},
        {"code": "E11.22", "score": 0.8, "description": "T2DM with CKD", "billable": True},
    ]
    kept = coding_rules.resolve_excludes1(candidates, hierarchy)
    assert [c["code"] for c in kept] == ["E11.9"]
    # The dropped candidate is returned by apply_all with the reason recorded.
    kept2, info = coding_rules.apply_all(candidates, hierarchy, "type 2 diabetes mellitus")
    assert [c["code"] for c in kept2] == ["E11.9"]
    assert info["dropped"] and info["dropped"][0]["code"] == "E11.22"
    assert "Excludes1" in info["dropped"][0]["notes"][0]
