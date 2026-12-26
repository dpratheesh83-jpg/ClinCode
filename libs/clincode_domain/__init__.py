"""Pure ClinCode domain library — no database, no HTTP, no models.

Every function here is deterministic and unit-testable in isolation.
Adapted/combined from the Velayutham-S M1, prakashkmb12 M3, ClaimLens and
Shelf-Sense source projects (see docs/SOURCES_AND_COMBINATION.md).
"""

from .codes import (
    CPT_PATTERN,
    ICD10CM_PATTERN,
    Code,
    Finding,
    InvalidCode,
    RuleSet,
    chapter_letter,
    is_unspecified,
    is_valid_cpt,
    is_valid_icd10cm,
    normalise,
    sequence,
)
from .compliance import (
    ComplianceError,
    ComplianceResult,
    ComplianceRuleSet,
    Gap,
    ScoringWeights,
    score_coding,
)
from .eligibility import (
    EligibilityError,
    EligibilityResult,
    evaluate_coding_eligibility,
)
from .models import (
    Assertion,
    AuditEntry,
    CodeSuggestion,
    CoderDecision,
    ConceptSpan,
    Encounter,
)
from .terminology import (
    TerminologyCatalog,
    TerminologyError,
    TerminologySnapshot,
)

__all__ = [
    "CPT_PATTERN",
    "ICD10CM_PATTERN",
    "Code",
    "Finding",
    "InvalidCode",
    "RuleSet",
    "chapter_letter",
    "is_unspecified",
    "is_valid_cpt",
    "is_valid_icd10cm",
    "normalise",
    "sequence",
    "ComplianceError",
    "ComplianceResult",
    "ComplianceRuleSet",
    "Gap",
    "ScoringWeights",
    "score_coding",
    "EligibilityError",
    "EligibilityResult",
    "evaluate_coding_eligibility",
    "Assertion",
    "AuditEntry",
    "CodeSuggestion",
    "CoderDecision",
    "ConceptSpan",
    "Encounter",
    "TerminologyCatalog",
    "TerminologyError",
    "TerminologySnapshot",
]
