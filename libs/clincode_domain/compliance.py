"""Pure coding-completeness scoring.

Adapted from Shelf-Sense ``libs/shelf_domain/compliance.py``: there, a shelf
photograph is scored against the planogram version in force that day
(availability / facings / position, weighted 0.45 / 0.30 / 0.25, with typed
gaps). Here, a coded encounter is scored against coding-quality dimensions:

  * evidence coverage  (0.45) — fraction of reported codes carrying an
    evidence span (ADR-0001 made measurable);
  * specificity        (0.30) — fraction of codes that are not
    unspecified / header codes;
  * validity           (0.25) — fraction of codes free of error findings.

Unmatched/non-codeable mentions are counted, not scored — the same
treatment Shelf-Sense gives facings with ``sku=None``. Three independently
testable stages (extraction, suggestion, validation) stay diagnosable
rather than hidden inside a single score.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .codes import Code, Finding, is_unspecified


class ComplianceError(ValueError):
    """Raised when compliance calculation receives invalid data."""


@dataclass(frozen=True)
class Gap:
    gap_type: str
    code: str | None
    expected: int
    observed: int
    severity: str


@dataclass(frozen=True)
class ComplianceResult:
    evidence_score: float
    specificity_score: float
    validity_score: float
    overall_score: float
    codes_total: int
    codes_compliant: int
    unmatched_mentions: int
    gaps: tuple[Gap, ...]


@dataclass
class ScoringWeights:
    evidence: float = 0.45
    specificity: float = 0.30
    validity: float = 0.25

    def validate(self) -> None:
        total = self.evidence + self.specificity + self.validity
        if abs(total - 1.0) > 1e-6:
            raise ComplianceError(f"weights must sum to 1.0, got {total}")


@dataclass
class ComplianceRuleSet:
    weights: ScoringWeights = field(default_factory=ScoringWeights)


def score_coding(
    codes: list[Code],
    findings: list[Finding],
    *,
    evidenced_codes: set[str] | None = None,
    unmatched_mentions: int = 0,
    rules: ComplianceRuleSet | None = None,
) -> ComplianceResult:
    """Score one coded encounter. ``evidenced_codes`` = codes (normalised)
    that carry at least one evidence span — normally every suggestion."""
    rules = rules or ComplianceRuleSet()
    rules.weights.validate()
    if not codes:
        raise ComplianceError("cannot score an encounter with no codes")

    evidenced = evidenced_codes or set()
    error_codes = {
        code
        for f in findings
        if f.severity == "error"
        for code in f.involved
    }

    gaps: list[Gap] = []
    compliant = 0
    evidenced_count = 0
    specific_count = 0
    valid_count = 0

    for item in codes:
        code = item.code
        has_evidence = code in evidenced
        is_specific = item.is_billable and not (
            item.is_unspecified or is_unspecified(code)
        )
        is_valid = code not in error_codes

        evidenced_count += int(has_evidence)
        specific_count += int(is_specific)
        valid_count += int(is_valid)

        if not has_evidence:
            gaps.append(Gap("missing_evidence", code, 1, 0, "high"))
        if not item.is_billable:
            gaps.append(Gap("header_code", code, 0, 1, "high"))
        elif not is_specific:
            gaps.append(Gap("unspecified_code", code, 1, 0, "medium"))
        if not is_valid:
            gaps.append(Gap("validation_error", code, 0, 1, "high"))

        if has_evidence and is_specific and is_valid:
            compliant += 1

    total = len(codes)
    evidence_score = evidenced_count / total
    specificity_score = specific_count / total
    validity_score = valid_count / total
    overall = (
        rules.weights.evidence * evidence_score
        + rules.weights.specificity * specificity_score
        + rules.weights.validity * validity_score
    )
    return ComplianceResult(
        evidence_score=round(evidence_score, 4),
        specificity_score=round(specificity_score, 4),
        validity_score=round(validity_score, 4),
        overall_score=round(overall, 4),
        codes_total=total,
        codes_compliant=compliant,
        unmatched_mentions=int(unmatched_mentions),
        gaps=tuple(gaps),
    )
