"""Coding-eligibility gate tests — ClaimLens eligibility pattern adapted."""

from datetime import date, datetime

import pytest

from libs.clincode_domain.eligibility import (
    EligibilityError,
    evaluate_coding_eligibility,
)

ADMITTED = datetime(2026, 1, 10, 9, 0)
DISCHARGED = datetime(2026, 1, 15, 11, 0)


def test_happy_path_is_eligible():
    result = evaluate_coding_eligibility(
        "DISCHARGE DIAGNOSIS\n1. Pneumonia",
        ADMITTED,
        DISCHARGED,
        principal_documented=True,
        coding_date=date(2026, 1, 15),
        snapshot_effective_from=date(2025, 10, 1),
    )
    assert result.is_eligible and result.passed
    assert result.reasons == ()


def test_empty_note_blocks_coding():
    result = evaluate_coding_eligibility("   ", ADMITTED, DISCHARGED)
    assert not result.is_eligible
    assert any("no note text" in r for r in result.reasons)


def test_incoherent_period_blocks_coding():
    result = evaluate_coding_eligibility("note", DISCHARGED, ADMITTED)
    assert not result.is_eligible
    assert any("precedes admitted_at" in r for r in result.reasons)


def test_terminology_not_effective_on_coding_date_blocks():
    result = evaluate_coding_eligibility(
        "note text",
        ADMITTED,
        DISCHARGED,
        coding_date=date(2024, 1, 1),
        snapshot_effective_from=date(2025, 10, 1),
    )
    assert not result.is_eligible
    assert any("precedes terminology" in r for r in result.reasons)


def test_missing_principal_documentation_blocks():
    result = evaluate_coding_eligibility(
        "note text", ADMITTED, DISCHARGED, principal_documented=False
    )
    assert not result.is_eligible
    assert any("principal" in r for r in result.reasons)


def test_missing_admission_is_a_programming_error():
    with pytest.raises(EligibilityError):
        evaluate_coding_eligibility("note", None, DISCHARGED)
