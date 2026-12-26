# Sources and combination provenance

This project was built by combining four source repositories (per the
project owner's instruction to "use all and create your own combination
and complete the project"). This file records what came from where, so
reviewers can audit the combination and the team can sort out licensing
deliberately.

**License status:** none of the four source repositories carried a LICENSE
file at the time of combination. Before any external redistribution,
confirm rights with each author and add a license to this repository.
Nothing here should be treated as legal advice.

## Provenance matrix

| Source repo | What it contributed to this combination |
|---|---|
| **Velayutham-S/Clincode** (ClinCode M1, 31 files) | The clean M1 foundation this repo grows from: overall layout (services/config/scripts/docs), PostgreSQL schema tables, `coding_rules.yml` / `section_headers.yml`, Makefile targets, docker-compose infra (Postgres/Qdrant/MinIO/Redis/MLflow), ADR-0001 (evidence span mandatory) and ADR-0002 (terminology as data), and the seed demo-note shape. Domain `codes.py` laterality logic and its test cases were merged with the M3 version. |
| **prakashkmb12-afk/ClinCode** (ClinCode M3, 169 files) | The M2/M3 substance: ICD-10 hierarchy as pure functions, the coding-rules chain (modifiers → prefer-specific → billability → Excludes1) and its rationale, BM25 sparse retriever, RRF fusion + recall/MRR evaluation, NER/assertion label sets and the assertion context builder (`[E]…[/E]` windows), gold-pair evaluation pattern, milestone definitions M1–M6, and the "synthetic data only" safety framing. Its ONNX/Qdrant production retriever is documented as the swap-in path; the offline BM25+lexical retriever keeps the same contract without model artifacts. |
| **sumithr23aiml-del/ClaimLens** (insurance claims, 167 files) | Architecture patterns transposed to medical coding: (1) *settlement arithmetic in pure code* → coding decisions (billability, Excludes1, sequencing, scoring) are deterministic pure functions, models only order candidates; (2) *policy snapshot at FNOL* → terminology snapshot frozen at coding time (ADR-0003); (3) eligibility gates with reasons → coding-eligibility gates; (4) strong pure-domain unit-test culture, mirrored in `tests/`. Domain content (claims/settlement) was **not** copied. |
| **Erenacherman/Shelf-Sence** (retail shelf intelligence, 33 files) | (1) *Planogram as versioned data with effective dates* → terminology releases resolved by coding date, never "latest" (reinforces ADR-0003); (2) *three independently testable stages* (detection/matching/compliance) → extraction/suggestion/validation (ADR-0004); (3) weighted compliance scoring with typed gaps and "unmatched are counted, not scored" → coding completeness score (`libs/clincode_domain/compliance.py`, same 0.45/0.30/0.25 weight shape). Domain content (shelf/SKU) was **not** copied. |

## What is new in this combination (not in any single source)

- `ml/src/clincode_ml/pipeline.py` — the first end-to-end vertical slice
  chaining sections → spans/assertions → retrieval → rules → validation →
  compliance → eligibility → audit trail, with **primary vs alternative**
  suggestions and an **encounter-level Excludes1** pass.
- Dependency-free metrics (no sklearn) and an offline `verify_m1.py`
  acceptance gate that runs in CI with no Postgres/Qdrant.
- Terminology snapshots with content hashes (`terminology_snapshots`,
  `coding_runs`) making every run reproducible.
- Four synthetic notes + a 15-pair gold set exercising negation, family
  history, historical mentions, possible/rule-out, manifestation-as-
  principal, laterality, and Excludes1 — each demo isolates one rule.
- Stdlib-only services (incl. coder-api) so the whole project runs with
  `python scripts/run_demo.py` and `pytest` alone.

## Deliberately not carried over

- Model artifacts (ONNX tokenizers/embedders/rerankers, ~4 MB) from the
  M3 repo — replaced by the documented production swap-in path.
- ClaimLens's fraud/forensics/damage ML and Shelf-Sense's vision stages —
  different domains; only their cross-domain patterns were transposed.
- Any real patient data — all demo text is synthetic.
