# ADR-0005: Coding decisions live in pure, deterministic code

**Status:** Accepted (from ClaimLens settlement-maths-in-pure-code)

## Context
Billability, Excludes1 conflicts, principal selection and completeness
scoring change what a claim asserts. If a model score silently decides
them, the decision is neither explainable nor reproducible.

## Decision
All such decisions are pure functions in `libs/clincode_domain`
(no database, no HTTP, no model). Retrieval scores may *order*
candidates; the fixed rules chain (modifiers → specificity →
billability → Excludes1) has the last word.

## Consequences
- Rules are testable with hand-worked examples before any model exists.
- Dropped candidates carry recorded reasons for the coder.
- Rule changes are code reviews, with tests — never model retrains.
