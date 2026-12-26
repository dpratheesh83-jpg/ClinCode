# ADR-0003: Snapshot the terminology at coding time

**Status:** Accepted (ClaimLens policy-snapshot-at-FNOL + Shelf-Sense
planogram-versioning patterns, transposed to terminology)

## Context
Terminology releases land while encounters are in flight. Coding a note
against "latest" makes results irreproducible and can silently change
codes under an in-review encounter.

## Decision
When a note is coded, freeze a `TerminologySnapshot` (code-set id,
release, effective window, content hash, records) and code against it.
The catalog resolves the release effective on the coding date — never
"latest". `terminology_snapshots` + `coding_runs` persist the freeze.

## Consequences
- Re-running an old encounter reproduces the original suggestion set exactly.
- Eligibility fails loudly if no release is effective on the coding date.
- Every coding query carries a temporal resolution step.
