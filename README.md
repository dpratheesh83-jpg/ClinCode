# ClinCode — Clinical Documentation & Medical Coding Automation

ClinCode automates the first pass of inpatient and outpatient medical coding.
Every suggested code carries the exact text span that justifies it, so a
certified coder reviews **evidence** rather than a black-box label.

> **Development scaffold, not a clinical product.** It does not process live
> patient charts, submit claims, or replace a certified coder. All demo
> records are synthetic. Never commit PHI, credentials, or licensed data
> (e.g. CPT descriptors without an AMA license) to Git.

## How it works

```
note ──► sections ──► evidence spans + assertions ──► hybrid retrieval over
        (offsets)     (present/absent/family/…)        a frozen terminology snapshot
                                                             │
                              coding rules (pure code): modifiers → specificity
                              → billability → Excludes1 ──► validation, principal
                              sequencing, completeness score ──► coder review
                              (accept / reject / amend — always human)
```

Key invariants, each enforced in code and tests:

- **Evidence mandatory (ADR-0001):** a `CodeSuggestion` cannot exist without
  the exact span text + character offsets it came from.
- **Terminology is versioned data (ADR-0002/0003):** code against the release
  effective on the coding date, frozen as a hashed snapshot — never "latest".
- **Decisions are pure code (ADR-0005):** billability, Excludes1, sequencing,
  eligibility and scoring are deterministic functions in
  `libs/clincode_domain`. Models/retrieval only *order* candidates.
- **Only `present` assertions are codeable:** negated ("denies fever"),
  family-history, historical (PMH) and possible ("cannot rule out") mentions
  never become suggestions.

## Quick start (no Docker needed)

Requires Python 3.11+. The core pipeline is standard-library only.

```bash
python scripts/run_demo.py                                  # code all 4 sample notes
python scripts/run_demo.py data/sample_notes/demo_sepsis.txt
python scripts/run_demo.py --json                           # machine-readable output
python scripts/run_demo.py --gold-eval                      # retrieval recall on gold set

pip install pytest pyyaml                                   # test dependencies
python -m pytest tests/ -q                                  # unit + pipeline tests
python scripts/verify_m1.py                                 # offline acceptance gate
```

Coder API (stdlib HTTP, zero deps):

```bash
python services/coder_api/src/main.py 8001 &
curl -s localhost:8001/health
curl -s -X POST localhost:8001/code-note -H 'Content-Type: application/json' \
  -d '{"text":"DISCHARGE DIAGNOSIS\n1. Pneumonia, unspecified organism"}'
```

## With Docker (backing services)

```bash
cp .env.example .env
make up        # PostgreSQL, Qdrant, MinIO, Redis, MLflow
make seed      # dry-run by default; --apply via scripts/seed_db.py --apply
make app       # optional: also build coder-api (:8001)
make verify    # offline gate (add --with-infra for live probes)
```

## Repository layout

| Path | What |
|---|---|
| `libs/clincode_domain/` | Pure domain: code validation, ICD hierarchy, coding rules, terminology snapshots, compliance scoring, eligibility gates |
| `ml/src/clincode_ml/` | Sections, assertion stage, NER baseline, BM25+RRF retrieval, coding-rule chain, evaluation metrics, `pipeline.py` (end-to-end slice) |
| `services/` | One thin adapter per stage: `document_intake`, `nlp_extraction`, `code_suggester`, `validation_agent`, `coder_api` |
| `config/` | `coding_rules.yml`, `section_headers.yml`, `terminology_icd10.json` (demo subset of ICD-10-CM) |
| `scripts/` | `init_db.sql` (15 tables), `seed_db.py`, `verify_m1.py`, `run_demo.py`, `download_datasets.py` |
| `data/sample_notes/` | 4 synthetic notes, each isolating one rule (negation, family history, manifestation principal, laterality…) |
| `data/annotation/` | Gold mention→code pairs for the retrieval gate (recall@1 = 1.0 on the demo set) |
| `docs/` | `architecture.md`, `coding_rules.md`, ADRs 0001–0006 |
| `tests/` | 77 tests: domain rules, hierarchy, snapshots, compliance, eligibility, extraction/assertion, retrieval, end-to-end pipeline |

## Milestones

| Milestone | Focus | Status |
|---|---|---|
| M1 | Infra, schema, terminology-as-data, pure domain rules | ✅ |
| M2 | Clinical NER + assertion classification | ✅ rule baselines w/ trained-model contract |
| M3 | Hybrid ICD-10 retrieval + coding rules | ✅ offline hybrid; Qdrant/ONNX path documented |
| M4 | Calibration & confidence bands | ◐ calibrated scores; banding policy is deployment-config |
| M5 | Coder review console & feedback | ◐ coder-api + decisions + drop explanations |
| M6 | Deployment, audit, drift monitoring | ◐ coding_runs/audit schema, CI gate, MLflow stack |

## Built by combining four projects

This repository is a combination of
[Velayutham-S/Clincode](https://github.com/Velayutham-S/Clincode) (M1 foundation),
[prakashkmb12-afk/ClinCode](https://github.com/prakashkmb12-afk/ClinCode) (M2/M3 ML + rules),
[sumithr23aiml-del/ClaimLens](https://github.com/sumithr23aiml-del/ClaimLens)
(pure-code decisions + snapshot-at-event pattern) and
[Erenacherman/Shelf-Sence](https://github.com/Erenacherman/Shelf-Sence)
(versioned-data + independently-testable-stages + compliance scoring patterns).
See [`docs/SOURCES_AND_COMBINATION.md`](docs/SOURCES_AND_COMBINATION.md) for the
full provenance matrix — **confirm licensing rights with each author and add a
LICENSE before external redistribution** (none of the sources carried one).

## Tech stack

Python 3.11 (stdlib-only core) · PostgreSQL 16 · Qdrant · MinIO · Redis ·
MLflow · Docker Compose · pytest · optional DVC for licensed corpora.
