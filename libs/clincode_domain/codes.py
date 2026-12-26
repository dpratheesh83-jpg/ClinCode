"""Pure ICD-10-CM / CPT structural validation and coding rules.

Combined from:
  * Velayutham-S/Clincode (M1) — laterality-aware ``is_unspecified`` and the
    original RuleSet behaviour/tests.
  * prakashkmb12-afk/ClinCode (M3) — stricter ``normalise`` (rejects embedded
    whitespace), ``is_unspecified`` metadata flag on ``Code``, and RuleSet
    input validation.

No database, no HTTP. Everything is a function of its arguments, so the
entire coding-rule surface is testable before a single model is trained.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Category letter excludes U: U-codes are a special-purpose chapter, not
# freely billable diagnoses in this project's terminology subset.
ICD10CM_PATTERN = re.compile(r"^[A-TV-Z][0-9][0-9A-Z](?:\.[0-9A-Z]{1,4})?$", re.ASCII)

# Category I: five digits, e.g. 99223
# Category II: four digits followed by a letter, e.g. 0001F
CPT_PATTERN = re.compile(r"^(?:[0-9]{5}|[0-9]{4}[A-Z])$", re.ASCII)

LATERALITY_CHAPTERS = ("S", "T", "M", "H")
UNSPECIFIED_MARKERS = (".9", ".90", ".99")


class InvalidCode(ValueError):
    """Raised when a code string cannot be normalized safely."""


@dataclass(frozen=True, slots=True)
class Code:
    code: str
    description: str
    is_billable: bool = True
    is_manifestation: bool = False
    requires_laterality: bool = False
    # Optional release metadata from the terminology file. Prefer this to
    # suffix heuristics when the loaded release provides it.
    is_unspecified: bool = False


@dataclass(frozen=True, slots=True)
class Finding:
    rule_code: str
    severity: str  # info | warning | error
    message: str
    involved: tuple[str, ...] = ()


def normalise(code: str) -> str:
    """Trim outer whitespace and uppercase; reject empty/embedded whitespace.

    The decimal point is significant and is preserved (contrast with
    ``hierarchy.normalise``, which re-inserts it by position for tree math).
    """
    if not isinstance(code, str):
        raise InvalidCode("code must be a string")
    cleaned = code.strip().upper()
    if not cleaned:
        raise InvalidCode("empty code")
    if any(char.isspace() for char in cleaned):
        raise InvalidCode("embedded whitespace is not allowed")
    return cleaned


def is_valid_icd10cm(code: str) -> bool:
    try:
        return ICD10CM_PATTERN.fullmatch(normalise(code)) is not None
    except InvalidCode:
        return False


def is_valid_cpt(code: str) -> bool:
    try:
        return CPT_PATTERN.fullmatch(normalise(code)) is not None
    except InvalidCode:
        return False


def chapter_letter(code: str) -> str:
    value = normalise(code)
    if not is_valid_icd10cm(value):
        raise InvalidCode(f"not a well-formed ICD-10-CM code: {value}")
    return value[0]


def is_unspecified(code: str) -> bool:
    """Heuristic only; authoritative status belongs in terminology metadata.

    Combines both source implementations:
      * prakashkmb12: ``.9`` / ``.90`` / ``.99`` suffixes.
      * Velayutham-S: injury/musculoskeletal/eye chapters encode laterality
        in the 6th compact character, so ``S72.009A`` is unspecified-side
        even though it does not end in ``.9``.
    """
    c = normalise(code)
    compact = c.replace(".", "")
    if compact.startswith(LATERALITY_CHAPTERS) and len(compact) >= 7:
        return compact[5] == "9"
    if "." in c and c.endswith(UNSPECIFIED_MARKERS):
        return True
    return False


@dataclass
class RuleSet:
    """Deterministic coding-rule surface (pure code, never a model).

    Pattern adapted from ClaimLens: settlement arithmetic lives in pure,
    tested code; here, *coding* decisions (what may be reported together,
    what may be principal) live in pure code.
    """

    max_unspecified_ratio: float = 0.25
    excludes1: set = field(default_factory=set)
    manifestation_codes: set = field(default_factory=set)

    def __post_init__(self) -> None:
        if not 0.0 <= self.max_unspecified_ratio <= 1.0:
            raise ValueError("max_unspecified_ratio must be between 0 and 1")
        normalized_pairs: set[frozenset] = set()
        for pair in self.excludes1:
            pair_set = frozenset(normalise(code) for code in pair)
            if len(pair_set) != 2:
                raise ValueError("each Excludes1 relation must contain exactly two codes")
            normalized_pairs.add(pair_set)
        self.excludes1 = normalized_pairs
        self.manifestation_codes = {
            normalise(code) for code in self.manifestation_codes
        }

    def validate_set(
        self, codes: list[Code], principal: str | None
    ) -> list[Finding]:
        findings: list[Finding] = []
        valid: list[tuple[Code, str]] = []

        for item in codes:
            try:
                value = normalise(item.code)
            except InvalidCode:
                findings.append(
                    Finding(
                        "STRUCT_INVALID",
                        "error",
                        f"{item.code!r} is not a valid code string",
                    )
                )
                continue
            if not is_valid_icd10cm(value):
                findings.append(
                    Finding(
                        "STRUCT_INVALID",
                        "error",
                        f"{value} is not a well-formed ICD-10-CM code",
                        (value,),
                    )
                )
                continue
            valid.append((item, value))
            if not item.is_billable:
                findings.append(
                    Finding(
                        "NOT_BILLABLE",
                        "error",
                        f"{value} is a header/non-billable code and cannot be reported",
                        (value,),
                    )
                )

        values = [value for _, value in valid]
        unique_values = sorted(set(values))
        for index, first in enumerate(unique_values):
            for second in unique_values[index + 1 :]:
                if frozenset((first, second)) in self.excludes1:
                    findings.append(
                        Finding(
                            "EXCLUDES1",
                            "error",
                            f"{first} and {second} can never be reported together",
                            (first, second),
                        )
                    )

        if principal is None:
            findings.append(
                Finding(
                    "NO_PRINCIPAL",
                    "error",
                    "Encounter has no principal diagnosis",
                )
            )
        else:
            try:
                principal_value = normalise(principal)
            except InvalidCode:
                principal_value = ""
            if not principal_value or not is_valid_icd10cm(principal_value):
                findings.append(
                    Finding(
                        "PRINCIPAL_INVALID",
                        "error",
                        "Principal diagnosis is not a well-formed ICD-10-CM code",
                    )
                )
            elif principal_value not in values:
                findings.append(
                    Finding(
                        "PRINCIPAL_NOT_IN_SET",
                        "error",
                        f"Principal {principal_value} is not among the reported codes",
                        (principal_value,),
                    )
                )
            elif principal_value in self.manifestation_codes or any(
                value == principal_value and item.is_manifestation
                for item, value in valid
            ):
                findings.append(
                    Finding(
                        "MANIFESTATION_PRINCIPAL",
                        "error",
                        f"{principal_value} is a manifestation code and cannot be principal",
                        (principal_value,),
                    )
                )

        for item, value in valid:
            if item.requires_laterality and (
                item.is_unspecified or is_unspecified(value)
            ):
                findings.append(
                    Finding(
                        "LATERALITY_UNSPECIFIED",
                        "warning",
                        f"{value} requires laterality but is unspecified",
                        (value,),
                    )
                )

        if values:
            flagged = sum(
                1
                for item, value in valid
                if item.is_unspecified or is_unspecified(value)
            )
            ratio = flagged / len(values)
            if ratio > self.max_unspecified_ratio:
                findings.append(
                    Finding(
                        "UNSPECIFIED_RATIO",
                        "warning",
                        f"{ratio:.0%} of codes are unspecified",
                    )
                )

        return findings


def sequence(codes: list[Code], principal: str) -> list[str]:
    """Principal first, then remaining codes in stable input order."""
    principal_value = normalise(principal)
    values = [normalise(item.code) for item in codes]
    if principal_value not in values:
        raise ValueError("principal must be present in codes")
    return [principal_value] + [v for v in values if v != principal_value]
