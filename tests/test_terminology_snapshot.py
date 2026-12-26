"""Snapshot/versioning tests — ClaimLens policy-snapshot + Shelf-Sense
planogram-version patterns applied to terminology (ADR-0002/0003)."""

from datetime import date

import pytest

from libs.clincode_domain.terminology import (
    TerminologyCatalog,
    TerminologyError,
    TerminologySnapshot,
)


def _snapshot(code_set_id, effective_from, effective_to, description="HTN"):
    return TerminologySnapshot.build(
        code_set_id=code_set_id,
        release_year=2026,
        effective_from=effective_from,
        effective_to=effective_to,
        records=[
            {
                "code": "I10",
                "description": description,
                "billable": True,
                "synonyms": ["hypertension"],
                "excludes1": [],
            },
            {
                "code": "R65.21",
                "description": "Severe sepsis with septic shock",
                "billable": True,
                "is_manifestation": True,
                "synonyms": ["septic shock"],
            },
        ],
    )


def test_catalog_resolves_by_coding_date_never_latest():
    catalog = TerminologyCatalog()
    catalog.add(_snapshot("FY2025", "2024-10-01", "2025-09-30", "old wording"))
    catalog.add(_snapshot("FY2026", "2025-10-01", None, "new wording"))

    old = catalog.snapshot_for(date(2025, 3, 1))
    new = catalog.snapshot_for(date(2026, 3, 1))
    assert old.code_set_id == "FY2025"
    assert new.code_set_id == "FY2026"
    # Re-coding a FY2025 encounter reproduces the FY2025 wording forever.
    assert old.by_code()["I10"]["description"] == "old wording"


def test_no_release_effective_raises():
    catalog = TerminologyCatalog([_snapshot("FY2026", "2025-10-01", None)])
    with pytest.raises(TerminologyError):
        catalog.snapshot_for(date(2020, 1, 1))


def test_hash_changes_when_terminology_changes():
    a = _snapshot("FY2026", "2025-10-01", None, "wording one")
    b = _snapshot("FY2026", "2025-10-01", None, "wording two")
    assert a.content_hash != b.content_hash
    assert a.content_hash == _snapshot("FY2026", "2025-10-01", None, "wording one").content_hash


def test_snapshot_derives_rules_inputs(snapshot):
    pairs = snapshot.excludes1_pairs()
    assert frozenset(("E11.9", "E11.22")) in pairs
    assert "R65.21" in snapshot.manifestation_codes()
    codes = {c.code: c for c in snapshot.codes()}
    assert codes["E11"].is_billable is False
    assert codes["S72.001A"].requires_laterality is True


def test_real_catalog_loads(snapshot):
    assert snapshot.code_set_id.startswith("ICD10CM")
    assert snapshot.is_effective_on(date(2026, 1, 1))
    assert not snapshot.is_effective_on(date(2020, 1, 1))
