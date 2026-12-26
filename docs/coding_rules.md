# ICD-10-CM conventions implemented in ClinCode

Every rule below is a pure function with a unit test using real codes.
If a rule is not here, it is not implemented — the gap is visible rather
than assumed. (Structure adapted from prakashkmb12-afk/ClinCode M3
`docs/coding_rules.md`; rule parameters live in `config/coding_rules.yml`.)

## Order of operations (fixed)

modifiers → specificity → billability → Excludes1

The retriever sorts first and the rules get the last word, because a
model can be wrong and a convention cannot.

## 1. Code the most specific code the documentation supports

`prefer_specific()` (`ml/src/clincode_ml/retrieval/rules.py`). When a
candidate is an ancestor of another candidate scored within 0.03 of it,
the ancestor is demoted by 0.10 — demoted, not deleted: a genuinely vague
note should still let the coder pick the less specific code.

Example: `E11` and `E11.9` both returned, scores 0.90 / 0.89 → `E11.9` first.

## 2. Never rank an unbillable code first

`demote_unbillable()` with `order()`. Billability is a HARD sort key, not
a score penalty: `E11` (a header) at 0.95 still sorts below `E11.9` at 0.60.

## 3. Excludes1 means never code both

`resolve_excludes1()` (per mention) plus the encounter-level pass in
`ml/src/clincode_ml/pipeline.py` (across mentions). Walking best-first, a
candidate that conflicts with a kept one is removed and the reason is
recorded for the coder. Conflicts are symmetric and inherited (a note on
`E11` excludes everything under it) — `libs/clincode_domain/hierarchy.py`.

## 4. Laterality, acuity and encounter refine — they never invent

`detect_modifiers()` + `modifier_bonus()`. A hint read from the mention
adds at most ~0.12, and only to a candidate whose own description
contains that hint. It breaks ties between siblings; it cannot overturn
retrieval. Example: "fracture of the left radius" promotes the left code.

## 5. Structural validation of the reported set

`RuleSet.validate_set()` (`libs/clincode_domain/codes.py`): well-formed
codes only, no header codes, no Excludes1 pairs, exactly one principal
that is present and never a manifestation code, laterality warnings,
and an unspecified-code ratio warning (>25%). `sequence()` puts the
principal first, then stable input order.

## 6. Eligibility gates before coding is trusted

`evaluate_coding_eligibility()` (`libs/clincode_domain/eligibility.py`,
the ClaimLens pattern): note present, coherent encounter period,
terminology release effective on the coding date, principal documented.

## 7. Completeness score

`score_coding()` (`libs/clincode_domain/compliance.py`, the Shelf-Sense
pattern): evidence coverage 0.45 + specificity 0.30 + validity 0.25,
with typed gaps (`missing_evidence`, `header_code`, `unspecified_code`,
`validation_error`). Unmatched mentions are counted, not scored.

## What is NOT implemented (by design, later milestones)

- Confidence banding/auto-accept thresholds (M4) — scores exist; policy
  for acting on them is a deployment decision requiring validation.
- Official-guideline sequencing beyond principal-first + manifestation
  rules, and combination-code logic (doc-driven, M5).
- CPT/PCS coding and any claim submission — out of scope.
