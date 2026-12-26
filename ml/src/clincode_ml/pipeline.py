"""End-to-end coding pipeline — the completed vertical slice.

    note text
      -> sections (offsets)
      -> concept spans + assertions        [ner/extractor + assertion]
      -> only codeable (present) mentions  [ADR-0001, labels.CODEABLE]
      -> hybrid retrieval candidates       [retrieval/retriever]
      -> coding-rule post-processing       [retrieval/rules: modifiers ->
                                            specificity -> billability ->
                                            Excludes1]
      -> deduplicated CodeSuggestions,     [every suggestion carries its
         each with mandatory evidence        exact evidence span]
      -> principal + sequencing + findings [clincode_domain.rules]
      -> completeness score                [clincode_domain.compliance]
      -> eligibility + audit trail         [clincode_domain.eligibility]

Three independently testable stages (extraction / suggestion /
validation — the Shelf-Sense pattern) so a failure in one is diagnosable
rather than hidden inside a single score. Coding decisions that could
affect a claim are deterministic functions in ``clincode_domain``; the
retrieval scores only *order* candidates (the ClaimLens principle:
arithmetic that matters lives in pure code, never in a model).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from libs.clincode_domain.codes import Code, RuleSet, sequence
from libs.clincode_domain.compliance import score_coding
from libs.clincode_domain.eligibility import evaluate_coding_eligibility
from libs.clincode_domain.hierarchy import Hierarchy
from libs.clincode_domain.models import CodeSuggestion
from libs.clincode_domain.terminology import TerminologySnapshot

from .ner.extractor import DictionaryExtractor, Mention
from .retrieval import rules as coding_rules
from .retrieval.retriever import LocalHybridRetriever
from .sections import detect_sections

# Principal-diagnosis evidence priority: a diagnosis stated in the
# discharge list outranks one only mentioned in passing in the HPI.
_SECTION_PRIORITY = {
    "discharge_dx": 4,
    "assessment_plan": 3,
    "hpi": 2,
    "chief_complaint": 1,
}


@dataclass
class CodedEncounter:
    encounter_id: str
    note_id: str
    code_set_id: str
    terminology_hash: str
    sections: list
    mentions: list[Mention]
    suggestions: list[CodeSuggestion]
    principal_code: str | None
    sequenced_codes: list[str]
    findings: list
    compliance: object | None
    eligibility: object
    dropped_candidates: list[dict] = field(default_factory=list)
    alternatives: list[CodeSuggestion] = field(default_factory=list)
    audit_trail: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "encounter_id": self.encounter_id,
            "note_id": self.note_id,
            "code_set_id": self.code_set_id,
            "terminology_hash": self.terminology_hash,
            "sections": [
                {"name": s.name, "start": s.start_offset, "end": s.end_offset}
                for s in self.sections
            ],
            "spans": [
                {
                    "start": m.span.start_offset,
                    "end": m.span.end_offset,
                    "text": m.span.surface_text,
                    "concept_type": m.span.concept_type,
                    "assertion": m.span.assertion,
                    "section": m.span.section,
                    "mapped_code": m.code,
                    "codeable": m.span.is_codeable,
                }
                for m in self.mentions
            ],
            "suggestions": [
                {
                    "rank": s.rank,
                    "code": s.code,
                    "description": s.description,
                    "confidence": round(s.confidence, 4),
                    # M4 presentation band — a display mapping over the
                    # calibrated score, never an auto-accept decision.
                    "band": (
                        "strong"
                        if s.confidence >= 0.8
                        else "review"
                        if s.confidence >= 0.5
                        else "low"
                    ),
                    "evidence_text": s.evidence_text,
                    "evidence_start": s.evidence_start,
                    "evidence_end": s.evidence_end,
                    "section": s.section,
                    "is_principal": s.code == self.principal_code,
                }
                for s in self.suggestions
            ],
            "principal_code": self.principal_code,
            "sequenced_codes": self.sequenced_codes,
            "findings": [
                {
                    "rule_code": f.rule_code,
                    "severity": f.severity,
                    "message": f.message,
                    "involved": list(f.involved),
                }
                for f in self.findings
            ],
            "compliance": (
                {
                    "evidence_score": self.compliance.evidence_score,
                    "specificity_score": self.compliance.specificity_score,
                    "validity_score": self.compliance.validity_score,
                    "overall_score": self.compliance.overall_score,
                    "gaps": [
                        {
                            "gap_type": g.gap_type,
                            "code": g.code,
                            "severity": g.severity,
                        }
                        for g in self.compliance.gaps
                    ],
                }
                if self.compliance
                else None
            ),
            "eligibility": {
                "is_eligible": self.eligibility.is_eligible,
                "reasons": list(self.eligibility.reasons),
            },
            "dropped_candidates": [
                {
                    "code": d.get("code"),
                    "notes": d.get("notes", []),
                    "excluded_by": d.get("excluded_by"),
                }
                for d in self.dropped_candidates
            ],
            "audit_trail": list(self.audit_trail),
        }


def _principal_for(suggestions: list[CodeSuggestion]) -> str | None:
    billable = [s for s in suggestions if s.is_billable]
    pool = billable or suggestions
    if not pool:
        return None
    ranked = sorted(
        pool,
        key=lambda s: (
            -_SECTION_PRIORITY.get(s.section or "", 0),
            -s.confidence,
            s.evidence_start,
        ),
    )
    return ranked[0].code


def code_note(
    text: str,
    snapshot: TerminologySnapshot,
    *,
    encounter_id: str = "demo-encounter",
    note_id: str = "demo-note",
    coding_date=None,
    admitted_at=None,
    discharged_at=None,
    candidates_per_mention: int = 3,
) -> CodedEncounter:
    """Code one note against a frozen terminology snapshot."""
    audit: list[str] = [
        f"[{datetime.now(timezone.utc).isoformat()}] coding started "
        f"encounter={encounter_id} note={note_id} "
        f"code_set={snapshot.code_set_id} hash={snapshot.content_hash}"
    ]
    sections = detect_sections(text)
    hierarchy = Hierarchy.from_records(snapshot.records)
    extractor = DictionaryExtractor(snapshot.records)
    retriever = LocalHybridRetriever(snapshot.records)

    mentions = extractor.extract(text, note_id, sections)
    audit.append(
        f"extracted {len(mentions)} spans "
        f"({sum(m.span.is_codeable for m in mentions)} codeable)"
    )

    primary_raw: list[CodeSuggestion] = []
    alternatives: list[CodeSuggestion] = []
    dropped: list[dict] = []
    for mention in mentions:
        span = mention.span
        if mention.code is None or not span.is_codeable:
            continue
        candidates = retriever.retrieve(span.surface_text, top_k=10)
        kept, info = coding_rules.apply_all(
            candidates, hierarchy, span.surface_text, context=span.section or ""
        )
        dropped.extend(info["dropped"])
        # The top candidate per mention is the *proposed* code. Lower
        # candidates are alternatives for the coder — they must not enter
        # principal selection, sequencing, validation, or compliance,
        # or the reported set would contain codes nobody proposed.
        for position, cand in enumerate(kept[:candidates_per_mention], start=1):
            sugg = CodeSuggestion(
                span_id=f"{mention.span.note_id}:{span.start_offset}-{span.end_offset}",
                code_set_id=snapshot.code_set_id,
                code=cand["code"],
                confidence=max(0.0, min(1.0, float(cand["score"]))),
                rank=position,
                evidence_text=span.surface_text,
                evidence_start=span.start_offset,
                evidence_end=span.end_offset,
                description=cand.get("description", ""),
                is_billable=bool(cand.get("billable", True)),
                assertion=span.assertion,
                section=span.section,
            )
            if position == 1:
                primary_raw.append(sugg)
            else:
                alternatives.append(sugg)

    # One primary suggestion per code. Best evidence = highest-priority
    # section (discharge > assessment > HPI ...), then confidence — so a
    # discharge-list mention wins over an incidental HPI mention.
    def _evidence_key(s: CodeSuggestion) -> tuple:
        return (
            _SECTION_PRIORITY.get(s.section or "", 0),
            s.confidence,
            -s.evidence_start,
        )

    best_by_code: dict[str, CodeSuggestion] = {}
    for sugg in primary_raw:
        current = best_by_code.get(sugg.code)
        if current is None or _evidence_key(sugg) > _evidence_key(current):
            best_by_code[sugg.code] = sugg

    # Encounter-level Excludes1: two different mentions can each propose
    # a code that may never be reported together (e.g. COPD-unspecified
    # in the HPI vs COPD-with-exacerbation in the discharge list). Walk
    # best-first, keep the winner, record the loser for the coder.
    primaries_sorted = sorted(
        best_by_code.values(),
        key=lambda s: (
            -_SECTION_PRIORITY.get(s.section or "", 0),
            -s.confidence,
            s.evidence_start,
        ),
    )
    kept_primaries: list[CodeSuggestion] = []
    for sugg in primaries_sorted:
        clash = next(
            (k for k in kept_primaries if hierarchy.conflicts(k.code, sugg.code)),
            None,
        )
        if clash is None:
            kept_primaries.append(sugg)
        else:
            dropped.append(
                {
                    "code": sugg.code,
                    "description": sugg.description,
                    "score": sugg.confidence,
                    "notes": [
                        f"dropped: encounter-level Excludes1 conflict with {clash.code}"
                    ],
                    "excluded_by": clash.code,
                }
            )
    audit.append(
        f"{len(kept_primaries)} primary suggestions after dedup + encounter Excludes1"
    )
    ordered = sorted(
        kept_primaries,
        key=lambda s: (-s.confidence, s.evidence_start, s.code),
    )
    suggestions: list[CodeSuggestion] = []
    for i, sugg in enumerate(ordered, start=1):
        suggestions.append(
            CodeSuggestion(
                span_id=sugg.span_id,
                code_set_id=sugg.code_set_id,
                code=sugg.code,
                confidence=sugg.confidence,
                rank=i,
                evidence_text=sugg.evidence_text,
                evidence_start=sugg.evidence_start,
                evidence_end=sugg.evidence_end,
                description=sugg.description,
                is_billable=sugg.is_billable,
                assertion=sugg.assertion,
                section=sugg.section,
            )
        )
    audit.append(f"{len(suggestions)} deduplicated suggestions")

    principal = _principal_for(suggestions)
    by_code = snapshot.by_code()
    domain_codes = snapshot.codes()
    domain_by_code = {c.code: c for c in domain_codes}
    proposed: list[Code] = []
    seen_codes: set[str] = set()
    for sugg in suggestions:
        if sugg.code in seen_codes:
            continue
        seen_codes.add(sugg.code)
        proposed.append(domain_by_code.get(sugg.code, Code(sugg.code, sugg.description)))
    if principal and principal not in seen_codes:
        proposed.append(domain_by_code.get(principal, Code(principal, "")))

    sequenced: list[str] = []
    if proposed and principal:
        try:
            sequenced = sequence(proposed, principal)
        except ValueError:
            sequenced = [c.code for c in proposed]

    rule_set = RuleSet(
        excludes1=snapshot.excludes1_pairs(),
        manifestation_codes=snapshot.manifestation_codes(),
    )
    findings = rule_set.validate_set(proposed, principal) if proposed else rule_set.validate_set([], principal)
    audit.append(
        f"validation findings: {len(findings)} "
        f"({sum(f.severity == 'error' for f in findings)} errors)"
    )

    compliance = None
    if proposed:
        unmatched = sum(
            1 for m in mentions if m.code is None or not m.span.is_codeable
        )
        compliance = score_coding(
            proposed,
            findings,
            evidenced_codes={s.code for s in suggestions},
            unmatched_mentions=unmatched,
        )

    coding_day = (
        coding_date
        or (discharged_at.date() if isinstance(discharged_at, datetime) else discharged_at)
        or snapshot.effective_from
    )
    if isinstance(coding_day, datetime):
        coding_day = coding_day.date()
    admitted = admitted_at or coding_day
    if isinstance(admitted, date) and not isinstance(admitted, datetime):
        admitted = datetime(admitted.year, admitted.month, admitted.day)
    discharged = discharged_at
    eligibility = evaluate_coding_eligibility(
        text,
        admitted,
        discharged,
        principal_documented=principal is not None,
        coding_date=coding_day if isinstance(coding_day, date) else None,
        snapshot_effective_from=snapshot.effective_from,
        snapshot_effective_to=snapshot.effective_to,
    )
    audit.append(
        "eligibility: "
        + ("eligible" if eligibility.is_eligible else f"NOT eligible {list(eligibility.reasons)}")
    )
    # Deduplicate drop explanations (the same conflict recurs per mention).
    seen_drops: set[tuple] = set()
    unique_dropped: list[dict] = []
    for entry in dropped:
        key = (
            entry.get("code"),
            entry.get("excluded_by"),
            tuple(entry.get("notes") or []),
        )
        if key not in seen_drops:
            seen_drops.add(key)
            unique_dropped.append(entry)
    dropped = unique_dropped

    audit.append("coding complete — awaiting human coder review (no auto-submission)")

    return CodedEncounter(
        encounter_id=encounter_id,
        note_id=note_id,
        code_set_id=snapshot.code_set_id,
        terminology_hash=snapshot.content_hash,
        sections=sections,
        mentions=mentions,
        suggestions=suggestions,
        principal_code=principal,
        sequenced_codes=sequenced,
        findings=findings,
        compliance=compliance,
        eligibility=eligibility,
        dropped_candidates=dropped,
        alternatives=alternatives,
        audit_trail=audit,
    )


def load_default_snapshot(path: str = "config/terminology_icd10.json") -> TerminologySnapshot:
    from libs.clincode_domain.terminology import TerminologyCatalog

    catalog = TerminologyCatalog.from_json_file(path)
    return catalog.snapshots[0]
