# ADR-0002: Terminology lives in data, never in code

**Status:** Accepted (from Velayutham-S/Clincode M1)

## Context
ICD-10-CM is revised annually and CPT quarterly. Hard-coding code lists
guarantees a stale system and makes historical re-coding impossible.

## Decision
`code_sets`, `codes`, and `code_relations` are loaded from published
release files (demo subset: `config/terminology_icd10.json`). Every
suggestion stores its code-set version.

## Consequences
- Annual updates are a data load, not a software release.
- Retrospective audits reproduce the original suggestion set.
- A loader/seed script and a version column on derived tables are required.
