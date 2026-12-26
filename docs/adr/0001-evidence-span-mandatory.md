# ADR-0001: Every code suggestion must carry an evidence span

**Status:** Accepted (from Velayutham-S/Clincode M1; enforced in code here)

## Context
Compliance will not accept a code that cannot be traced to documentation.
A classifier that predicts codes directly from the whole note gives no such trace.

## Decision
The pipeline is span-first. `code_suggestions` has a `NOT NULL` foreign key
to `concept_spans`, and the `CodeSuggestion` dataclass refuses to construct
without `evidence_text` whose length matches its character offsets.

## Consequences
- Every suggestion is auditable and reviewable in the console.
- Coder feedback becomes span-level training data for M2.
- End-to-end multi-label classifiers are ruled out as the primary path.
- Offset-stable text storage is required from M1 onward.
