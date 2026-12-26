"""Pure encounter coding-eligibility evaluation.

Adapted from ClaimLens ``libs/claim_domain/eligibility.py``: there, a claim
must pass policy-status / period / waiting-period / peril gates before any
settlement arithmetic runs. Here, an encounter must pass coding gates
before any suggestion is trusted:

  1. a note exists and is non-empty;
  2. the encounter period is coherent (discharge not before admission);
  3. a terminology release is effective on the discharge (coding) date —
     the snapshot gate from ADR-0003;
  4. the principal diagnosis is documented somewhere in the note.

Gates return reasons, never raise on bad encounter data — ClaimLens's
``EligibilityResult(is_eligible, reasons)`` shape, kept deliberately.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


class EligibilityError(ValueError):
    pass


@dataclass(frozen=True)
class EligibilityResult:
    is_eligible: bool
    reasons: tuple[str, ...] = ()

    @property
    def passed(self) -> bool:
        return self.is_eligible


def _as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    return value


def check_note_present(note_text: str | None) -> tuple[bool, str | None]:
    if note_text and note_text.strip():
        return True, None
    return False, "encounter has no note text to code"


def check_period(admitted_at, discharged_at) -> tuple[bool, str | None]:
    if admitted_at is None:
        raise EligibilityError("admitted_at is required")
    if discharged_at is not None and discharged_at < admitted_at:
        return False, "discharged_at precedes admitted_at"
    return True, None


def check_terminology_effective(
    coding_date, snapshot_effective_from, snapshot_effective_to=None
) -> tuple[bool, str | None]:
    day = _as_date(coding_date)
    start = _as_date(snapshot_effective_from)
    end = _as_date(snapshot_effective_to) if snapshot_effective_to else None
    if day < start:
        return False, (
            f"coding date {day} precedes terminology effective_from {start}"
        )
    if end is not None and day > end:
        return False, f"coding date {day} is after terminology effective_to {end}"
    return True, None


def evaluate_coding_eligibility(
    note_text: str | None,
    admitted_at,
    discharged_at=None,
    principal_documented: bool = True,
    *,
    coding_date=None,
    snapshot_effective_from=None,
    snapshot_effective_to=None,
) -> EligibilityResult:
    reasons: list[str] = []

    ok, reason = check_note_present(note_text)
    if not ok and reason:
        reasons.append(reason)

    ok, reason = check_period(admitted_at, discharged_at)
    if not ok and reason:
        reasons.append(reason)

    if coding_date is not None and snapshot_effective_from is not None:
        ok, reason = check_terminology_effective(
            coding_date, snapshot_effective_from, snapshot_effective_to
        )
        if not ok and reason:
            reasons.append(reason)

    if not principal_documented:
        reasons.append("no principal diagnosis is documented in the note")

    return EligibilityResult(is_eligible=not reasons, reasons=tuple(reasons))
