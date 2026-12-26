"""End-to-end pipeline tests over the four synthetic sample notes."""

import json

import pytest

from clincode_ml.pipeline import code_note


@pytest.fixture()
def coded(snapshot, note_texts):
    return {
        name: code_note(text, snapshot, encounter_id=name, note_id=name)
        for name, text in note_texts.items()
    }


def test_every_suggestion_evidence_is_exact_slice(coded, note_texts):
    for name, result in coded.items():
        text = note_texts[name]
        assert result.suggestions, f"{name} produced no suggestions"
        for sugg in result.suggestions:
            assert text[sugg.evidence_start : sugg.evidence_end] == sugg.evidence_text
            assert sugg.evidence_text.strip()


def test_no_suggestion_comes_from_non_codeable_span(coded):
    for result in coded.values():
        for sugg in result.suggestions:
            assert sugg.assertion == "present"


def test_pneumonia_principal_and_sequence(coded):
    result = coded["demo_pneumonia"]
    assert result.principal_code == "J18.9"
    assert result.sequenced_codes[0] == "J18.9"
    assert set(result.sequenced_codes) == {"J18.9", "E11.9", "I10"}


def test_diabetes_ckd_principal_is_combination_code(coded):
    result = coded["demo_diabetes_ckd"]
    assert result.principal_code == "E11.22"
    assert set(result.sequenced_codes) == {"E11.22", "N18.30", "J44.1"}
    # Encounter-level Excludes1 dropped the HPI COPD-unspecified proposal.
    dropped_codes = [d.get("code") for d in result.dropped_candidates]
    assert "J44.9" in dropped_codes


def test_sepsis_principal_is_never_the_manifestation(coded):
    result = coded["demo_sepsis"]
    assert result.principal_code == "A41.9"
    assert "R65.21" in result.sequenced_codes
    assert not any(
        f.rule_code == "MANIFESTATION_PRINCIPAL" and f.severity == "error"
        for f in result.findings
    )


def test_fracture_laterality_and_perfect_compliance(coded):
    result = coded["demo_fracture"]
    assert result.sequenced_codes == ["S72.001A"]
    assert result.compliance is not None
    assert result.compliance.overall_score == 1.0
    assert not any(f.severity == "error" for f in result.findings)
    # The denied left-side fracture must not be suggested.
    assert "S72.002A" not in result.sequenced_codes


def test_no_error_findings_on_sample_notes(coded):
    for name, result in coded.items():
        errors = [f for f in result.findings if f.severity == "error"]
        assert errors == [], f"{name}: {errors}"


def test_all_sample_notes_eligible(coded):
    for result in coded.values():
        assert result.eligibility.is_eligible


def test_result_is_json_serializable_with_audit_trail(coded):
    payload = coded["demo_pneumonia"].to_dict()
    encoded = json.dumps(payload)
    assert "audit_trail" in encoded
    assert payload["principal_code"] == "J18.9"
    assert payload["suggestions"][0]["evidence_text"]


def test_snapshot_hash_is_stamped_on_result(coded, snapshot):
    for result in coded.values():
        assert result.code_set_id == snapshot.code_set_id
        assert result.terminology_hash == snapshot.content_hash
