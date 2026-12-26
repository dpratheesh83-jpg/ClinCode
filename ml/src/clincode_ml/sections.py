"""Note-section detection with character offsets.

Mirrors ``config/section_headers.yml`` (Velayutham-S M1, extended with the
family-history / review-of-systems sections from the prakashkmb12 M2 gold
set) in code, so the offline demo needs no YAML dependency. Sections are
whole-line headings; every span downstream carries its section because
assertion classification and principal-diagnosis selection both need it.
"""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_SECTION_HEADERS: dict[str, list[str]] = {
    "chief_complaint": ["chief complaint", "cc", "presenting complaint"],
    "hpi": ["history of present illness", "hpi"],
    "past_medical": ["past medical history", "pmh", "medical history"],
    "family_history": ["family history"],
    "review_of_systems": ["review of systems", "ros"],
    "medications": ["medications", "meds on admission", "home medications"],
    "allergies": ["allergies", "drug allergies"],
    "physical_exam": ["physical examination", "physical exam", "pe"],
    "assessment_plan": ["assessment and plan", "a/p", "impression and plan"],
    "hospital_course": ["hospital course", "brief hospital course"],
    "discharge_dx": ["discharge diagnosis", "discharge diagnoses", "final diagnoses"],
    "procedures": ["procedures", "operations performed"],
}


@dataclass(frozen=True)
class NoteSection:
    name: str
    start_offset: int
    end_offset: int


def _alias_map(headers: dict[str, list[str]]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for canonical, aliases in headers.items():
        mapping[canonical.lower()] = canonical
        for alias in aliases:
            mapping[alias.lower()] = canonical
    return mapping


def detect_sections(
    text: str, headers: dict[str, list[str]] | None = None
) -> list[NoteSection]:
    """Headings are whole lines (optionally colon-terminated)."""
    mapping = _alias_map(headers or DEFAULT_SECTION_HEADERS)
    headings: list[tuple[int, str]] = []  # (line start offset, canonical)
    offset = 0
    for line in text.splitlines(keepends=True):
        stripped = line.strip().rstrip(":").strip().lower()
        canonical = mapping.get(stripped)
        if canonical:
            headings.append((offset, canonical))
        offset += len(line)
    sections: list[NoteSection] = []
    for i, (start, name) in enumerate(headings):
        end = headings[i + 1][0] if i + 1 < len(headings) else len(text)
        sections.append(NoteSection(name=name, start_offset=start, end_offset=end))
    return sections


def section_at(sections: list[NoteSection], offset: int) -> str | None:
    for section in sections:
        if section.start_offset <= offset < section.end_offset:
            return section.name
    return None
