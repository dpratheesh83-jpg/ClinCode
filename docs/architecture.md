# ClinCode Architecture (combined project)

ClinCode automates the first pass of inpatient/outpatient medical coding.
Every suggested code carries the exact text span that justifies it, so a
certified coder reviews evidence rather than a black-box label.

## Pipeline

```
note / PDF upload
      |
      v
[document-intake] --MinIO--> original   --Postgres--> encounter + note (offset-stable)
      |
      v
[nlp-extraction]  sections -> concept spans (offset, text, concept, assertion, section)
      |           only assertion=present is codeable
      v
[code-suggester]  hybrid retrieval (BM25 + dense/lexical, RRF) over a
      |           *frozen terminology snapshot* -> candidates per span
      v
            coding-rule post-processing (fixed order, pure code):
            modifiers -> prefer-specific -> billability (hard sort) -> Excludes1
      |
      v
[validation-agent] structural rules, principal/sequencing, eligibility gates,
      |            completeness score (evidence/specificity/validity)
      v
[coder-api] -> coder worklist: accept / reject / amend, with audit trail.
               Nothing is submitted to a payer automatically.
```

Three stages — **extraction**, **suggestion**, **validation** — are
independently testable (the Shelf-Sense pattern), so a failure in one is
diagnosable instead of hidden inside a single score.

## Milestones and what is implemented here

| Milestone | Focus | Status in this repo |
|---|---|---|
| M1 | Architecture, infrastructure, schema, terminology-as-data, pure domain rules | ✅ `scripts/init_db.sql`, `docker-compose.yml`, `libs/clincode_domain`, `config/` |
| M2 | Clinical NER + assertion classification | ✅ deterministic baselines with the trained-model contract (`ml/src/clincode_ml/ner`, `assertion`); trained token-classifier swaps in behind `Mention` |
| M3 | ICD-10 retrieval + reranking + coding rules | ✅ offline hybrid (BM25 + lexical, RRF) + full rules chain; Qdrant/ONNX production path documented in `services/code_suggester` |
| M4 | Calibration & confidence bands | ◐ calibrated 0–1 scores from RRF + lexical agreement; banding (auto-suggest / review / low) is a presentation-layer mapping over `confidence` |
| M5 | Coder review console & feedback | ◐ `coder-api` (code-note + decisions), alternatives & dropped-candidate explanations for why a code is missing |
| M6 | Deployment, audit, drift monitoring | ◐ `coding_runs` + `audit_log` schema, offline `scripts/verify_m1.py` gate, CI; drift monitoring hooks into MLflow |

## Design principles (see docs/adr/)

1. **Evidence span mandatory** (ADR-0001) — enforced in the
   `CodeSuggestion` type itself, not just in the database.
2. **Terminology is versioned data** (ADR-0002), **snapshotted at coding
   time** (ADR-0003) — code against the release effective on the coding
   date, freeze its hash on every run, never "latest".
3. **Decisions that matter are pure code** (ADR-0005) — billability,
   Excludes1, principal/sequencing, eligibility and scoring are
   deterministic functions; retrieval scores only *order* candidates.
4. **Rules order is fixed** (ADR-0006): modifiers → specificity →
   billability → Excludes1. The model sorts first; conventions get the
   last word.

## Repository layout

```
libs/clincode_domain/   pure domain: codes, hierarchy, rules, terminology
                        snapshots, compliance scoring, eligibility, models
ml/src/clincode_ml/     sections, assertion (context + baseline), NER baseline,
                        retrieval (BM25, RRF, rules, local hybrid), evaluation,
                        pipeline.py (the vertical slice)
services/               one container per stage (document_intake,
                        nlp_extraction, code_suggester, validation_agent,
                        coder_api) — thin adapters over the layers above
config/                 coding_rules.yml, section_headers.yml,
                        terminology_icd10.json (demo subset; load full
                        licensed releases in production)
scripts/                init_db.sql, seed_db.py, verify_m1.py (offline gate),
                        run_demo.py, download_datasets.py
data/sample_notes/      synthetic demo notes (the only note text in Git)
data/annotation/        gold mention->code pairs for the retrieval gate
docs/adr/               architecture decision records
tests/                  unit + end-to-end pipeline tests (no infra needed)
```

## Deployment notes

- `make up` starts only backing services (Postgres, Qdrant, MinIO, Redis,
  MLflow). `make app` additionally builds `coder-api` (profile `app`).
- The core pipeline is stdlib-only: `python scripts/run_demo.py` needs no
  Docker, database, vector store, or model artifacts.
- Production terminology: load the complete ICD-10-CM release files into
  `code_sets`/`codes`/`terminology_snapshots`; CPT requires an AMA license.
