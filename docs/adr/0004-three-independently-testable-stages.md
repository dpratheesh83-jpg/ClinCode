# ADR-0004: Extraction, suggestion and validation are separate stages

**Status:** Accepted (from Shelf-Sense detection/matching/compliance)

## Context
A single end-to-end score cannot say whether a bad code came from a missed
span, a bad ranking, or a broken rule — so it cannot be fixed surgically.

## Decision
Three independently testable stages with typed contracts between them:
extraction (`Mention`: span + assertion + section), suggestion
(`CodeSuggestion`: code + mandatory evidence), validation (`Finding`s +
compliance gaps). Unmatched mentions are counted, not scored.

## Consequences
- Each stage has its own unit tests and evaluation metrics.
- A trained model can replace a baseline stage without touching the others.
- The pipeline must define how stage outputs compose (primary vs
  alternative suggestions; encounter-level Excludes1).
