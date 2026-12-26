"""Dictionary/rule concept extraction with exact character offsets.

The production M2 stage is a trained token-classification NER
(prakashkmb12 ``ner/train_ner.py``). This extractor is the deterministic
baseline with the same output contract (``ConceptSpan`` with assertion +
section): terminology synonyms are matched longest-first, overlaps are
resolved in favour of the longest, billable, most specific phrase, and
every span's surface text is a literal slice of the note.

Also extracts a small medication/procedure lexicon. Those spans are real
evidence of care but do not map to ICD-10-CM diagnosis codes in this
project, so the pipeline reports them as unmatched mentions — visible,
never silently dropped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from libs.clincode_domain.models import ConceptSpan

from ..assertion.rule_based import classify_assertion
from ..sections import NoteSection, section_at

# Small demo lexicon; production extraction of meds/procedures is the
# trained M2 model (labels.py), not entries in source code.
MEDICATIONS = (
    "furosemide", "metoprolol", "metformin", "lisinopril", "atorvastatin",
    "amoxicillin", "insulin glargine",
)
PROCEDURES = (
    "chest radiograph", "chest x-ray", "transthoracic echocardiogram",
    "echocardiogram", "total hip arthroplasty", "comprehensive metabolic panel",
)


@dataclass(frozen=True)
class Mention:
    span: ConceptSpan
    code: str | None  # ICD-10 code this mention maps to, or None (med/proc)


def _phrase_pattern(phrase: str) -> re.Pattern:
    return re.compile(
        r"(?<![A-Za-z0-9])" + re.escape(phrase) + r"(?![A-Za-z0-9])",
        re.IGNORECASE,
    )


class DictionaryExtractor:
    """Longest-match dictionary NER over a terminology snapshot."""

    def __init__(self, records):
        self.records = list(records)
        self._phrases: list[tuple[str, dict]] = []
        for rec in self.records:
            phrases = set()
            for phrase in rec.get("synonyms") or []:
                phrases.add(phrase.lower())
            if rec.get("description"):
                phrases.add(rec["description"].lower())
            for phrase in phrases:
                self._phrases.append((phrase, rec))
        for phrase in MEDICATIONS:
            self._phrases.append((phrase, {"_kind": "medication"}))  # type: ignore[arg-type]
        for phrase in PROCEDURES:
            self._phrases.append((phrase, {"_kind": "procedure"}))  # type: ignore[arg-type]

    def extract(
        self, text: str, note_id: str, sections: list[NoteSection]
    ) -> list[Mention]:
        candidates: list[tuple[int, int, int, str | None, str]] = []
        # (start, end, priority, code, concept_type)
        for phrase, rec in self._phrases:
            kind = rec.get("_kind")  # type: ignore[union-attr]
            code = None if kind else rec["code"]  # type: ignore[index]
            concept_type = kind or rec.get("concept_type", "diagnosis")  # type: ignore[union-attr]
            billable_rank = 0 if kind or rec.get("billable", True) else 1  # type: ignore[union-attr]
            for m in _phrase_pattern(phrase).finditer(text):
                length = m.end() - m.start()
                # Longest phrase wins; then billable; then deeper code.
                depth = code.count(".") + len(code.split(".")[-1]) if code and "." in code else 0
                priority = (length, -billable_rank, depth)
                candidates.append((m.start(), m.end(), priority, code, concept_type))  # type: ignore[arg-type]

        candidates.sort(key=lambda c: (-c[2][0], -c[2][2], c[0]))
        occupied: list[tuple[int, int]] = []
        mentions: list[Mention] = []
        for start, end, _prio, code, concept_type in candidates:
            if any(start < e and s < end for s, e in occupied):
                continue
            occupied.append((start, end))
            section = section_at(sections, start)
            assertion = classify_assertion(text, start, end, section)
            span = ConceptSpan(
                note_id=note_id,
                start_offset=start,
                end_offset=end,
                surface_text=text[start:end],
                concept_type=concept_type,
                assertion=assertion,  # type: ignore[arg-type]
                section=section,
            )
            mentions.append(Mention(span=span, code=code))
        mentions.sort(key=lambda m: m.span.start_offset)
        return mentions
