"""Label sets (spec FR-5/FR-6), adapted from prakashkmb12-afk/ClinCode.

The trained-model stages (NER / assertion classifiers, M2 in the source
project) train against exactly these labels. The rule-based baselines in
this repo emit the same label space, so swapping a baseline for a trained
model does not change any downstream contract.
"""

ENTITY_LABELS = ["condition", "procedure", "medication", "anatomy"]
BIO_TAGS = ["O"] + [f"{p}-{lab.upper()}" for lab in ENTITY_LABELS for p in ("B", "I")]
TAG2ID = {t: i for i, t in enumerate(BIO_TAGS)}
ID2TAG = {i: t for t, i in TAG2ID.items()}

ASSERTIONS = ["present", "absent", "possible", "conditional", "historical", "family"]
ASSERT2ID = {a: i for i, a in enumerate(ASSERTIONS)}

# Only "present" is codeable by default; see libs.clincode_domain.models.
CODEABLE = {"present"}
MIN_SUPPORT = 30  # per assertion value in a production gold set
