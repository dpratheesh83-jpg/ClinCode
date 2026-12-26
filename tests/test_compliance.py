"""Completeness scoring tests — Shelf-Sense compliance pattern adapted:

perfect coding scores 1.0; missing evidence is a high-severity gap;
header codes and unspecified codes are typed gaps; unmatched mentions
are counted, not scored; weights must sum to 1.0.
"""

import pytest

from libs.clincode_domain.codes import Code, Finding
from libs.clincode_domain.compliance import (
    ComplianceError,
    ComplianceRuleSet,
    ScoringWeights,
    score_coding,
)


def perfect_codes():
    return [
        Code("J18.9", "Pneumonia, unspecified organism", is_unspecified=True),
        Code("I10", "Essential hypertension"),
    ]


def test_perfect_specific_coding_scores_one():
    # J18.9 is metadata-unspecified, so use a fully specific set for 1.0.
    codes = [Code("E11.22", "T2DM with CKD"), Code("I10", "HTN")]
    res = score_coding(codes, [], evidenced_codes={"E11.22", "I10"})
    assert res.overall_score == pytest.approx(1.0)
    assert res.gaps == ()


def test_missing_evidence_is_high_severity_gap():
    res = score_coding(perfect_codes(), [], evidenced_codes={"I10"})
    assert res.evidence_score == pytest.approx(0.5)
    gap = [g for g in res.gaps if g.gap_type == "missing_evidence"]
    assert len(gap) == 1 and gap[0].severity == "high" and gap[0].code == "J18.9"


def test_header_code_flagged_and_unspecified_flagged():
    codes = [
        Code("E11", "T2DM header", is_billable=False),
        Code("J18.9", "Pneumonia", is_unspecified=True),
    ]
    res = score_coding(codes, [], evidenced_codes={"E11", "J18.9"})
    types = {g.gap_type for g in res.gaps}
    assert "header_code" in types
    assert "unspecified_code" in types
    assert res.specificity_score == 0.0


def test_validation_errors_lower_validity():
    findings = [Finding("EXCLUDES1", "error", "conflict", ("I10",))]
    res = score_coding([Code("I10", "HTN")], findings, evidenced_codes={"I10"})
    assert res.validity_score == 0.0
    assert any(g.gap_type == "validation_error" for g in res.gaps)


def test_unmatched_mentions_counted_not_scored():
    res = score_coding(
        [Code("I10", "HTN")], [], evidenced_codes={"I10"}, unmatched_mentions=3
    )
    assert res.unmatched_mentions == 3
    assert res.overall_score == pytest.approx(1.0)


def test_empty_code_set_rejected():
    with pytest.raises(ComplianceError):
        score_coding([], [])


def test_weights_must_sum_to_one():
    rules = ComplianceRuleSet(weights=ScoringWeights(0.5, 0.5, 0.5))
    with pytest.raises(ComplianceError):
        score_coding([Code("I10", "HTN")], [], evidenced_codes={"I10"}, rules=rules)
