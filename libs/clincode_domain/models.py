"""Small immutable domain records shared by services, ML stages and tests.

Merged from:
  * prakashkmb12-afk/ClinCode ``models.py`` — Encounter / ConceptSpan /
    CodeSuggestion invariants (offset width must match surface text).
  * Velayutham-S/Clincode schema — coder decisions and audit actions.
  * ADR-0001 (evidence span mandatory) — enforced here, in the type itself:
    a ``CodeSuggestion`` cannot be constructed without the exact evidence
    text and its character offsets.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

Assertion = Literal[
    "present", "absent", "possible", "conditional", "historical", "family"
]

# Only these assertions may produce a code suggestion (FR-8 in the source
# specs). Historical is a terminology/config decision, never a silent default.
CODEABLE_ASSERTIONS = ("present",)


@dataclass(frozen=True, slots=True)
class Encounter:
    encounter_id: str
    patient_ref: str
    encounter_type: str
    admitted_at: datetime
    discharged_at: datetime | None = None

    def __post_init__(self) -> None:
        if not self.encounter_id or not self.patient_ref:
            raise ValueError("encounter_id and patient_ref are required")
        if self.discharged_at is not None and self.discharged_at < self.admitted_at:
            raise ValueError("discharged_at cannot precede admitted_at")


@dataclass(frozen=True, slots=True)
class ConceptSpan:
    """An extracted mention with exact character offsets into the note."""

    note_id: str
    start_offset: int
    end_offset: int
    surface_text: str
    concept_type: str  # diagnosis | procedure | medication | finding | anatomy
    assertion: Assertion = "present"
    section: str | None = None

    def __post_init__(self) -> None:
        if self.start_offset < 0 or self.end_offset <= self.start_offset:
            raise ValueError(
                "span offsets must satisfy 0 <= start_offset < end_offset"
            )
        if len(self.surface_text) != self.end_offset - self.start_offset:
            raise ValueError(
                "surface_text length must match the half-open span width"
            )

    @property
    def is_codeable(self) -> bool:
        return self.assertion in CODEABLE_ASSERTIONS

    def key(self, doc_id: str = "") -> tuple:
        """Exact-match evaluation key: (doc, start, end, concept_type)."""
        return (doc_id or self.note_id, self.start_offset, self.end_offset, self.concept_type)


@dataclass(frozen=True, slots=True)
class CodeSuggestion:
    """A candidate code. ADR-0001: evidence is mandatory, not metadata."""

    span_id: str
    code_set_id: str
    code: str
    confidence: float
    rank: int
    evidence_text: str
    evidence_start: int
    evidence_end: int
    description: str = ""
    is_billable: bool = True
    assertion: Assertion = "present"
    section: str | None = None

    def __post_init__(self) -> None:
        if not self.span_id or not self.code_set_id or not self.code:
            raise ValueError("span_id, code_set_id and code are required")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be in [0, 1]")
        if self.rank < 1:
            raise ValueError("rank must be >= 1")
        if not self.evidence_text.strip():
            raise ValueError(
                "ADR-0001: a code suggestion must carry an evidence span"
            )
        if self.evidence_start < 0 or self.evidence_end <= self.evidence_start:
            raise ValueError("evidence offsets must satisfy 0 <= start < end")
        if len(self.evidence_text) != self.evidence_end - self.evidence_start:
            raise ValueError(
                "evidence_text length must match the evidence span width"
            )


@dataclass(frozen=True, slots=True)
class CoderDecision:
    encounter_id: str
    coder_id: str
    action: str  # accept | reject | amend | add_manual
    suggestion_id: str | None = None
    final_code: str | None = None
    rationale: str = ""

    def __post_init__(self) -> None:
        if self.action not in ("accept", "reject", "amend", "add_manual"):
            raise ValueError(f"unknown coder action: {self.action!r}")
        if self.action in ("amend", "add_manual") and not self.final_code:
            raise ValueError("amend/add_manual decisions require final_code")


@dataclass(frozen=True, slots=True)
class AuditEntry:
    actor: str
    action: str
    resource_type: str
    resource_id: str
    detail: str = ""
