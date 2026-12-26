#!/usr/bin/env python3
"""Dataset acquisition guidance — this script downloads NOTHING by default.

Kept from the shared M1 pattern of all four source projects (each shipped
a ``download_datasets.py``): acquisitions are explicit, licensed, and
reviewed, because DVC versions files but does not make data private,
encrypted, de-identified, or compliant.

    python scripts/download_datasets.py          # list sources + rules
    python scripts/download_datasets.py --eligible-only   # same, machine-readable-ish
"""

from __future__ import annotations

SOURCES = [
    {
        "name": "ICD-10-CM tabular/index release files",
        "from": "CMS (public) — annual release",
        "use": "terminology load (scripts/seed_db.py / a release loader)",
        "note": "Load the full release; config/terminology_icd10.json is a demo subset only.",
    },
    {
        "name": "CPT code descriptors",
        "from": "AMA — LICENSED",
        "use": "only under an applicable license",
        "note": "Never redistribute CPT descriptors in Git without a license.",
    },
    {
        "name": "n2c2 / i2b2 2010 de-identified corpus",
        "from": "i2b2/NLP2Clinical — application-gated",
        "use": "M2 NER/assertion training + gold annotation (labels.py mappings)",
        "note": "Requires data-use agreement; keep behind DVC/.gitignore, never commit notes.",
    },
    {
        "name": "Synthetic demo notes",
        "from": "data/sample_notes/ (in this repo)",
        "use": "offline demo, tests, CI",
        "note": "Synthetic only — no PHI. This is the ONLY note text allowed in Git.",
    },
]


def main() -> int:
    for src in SOURCES:
        print(f"- {src['name']}\n    from: {src['from']}\n    use:  {src['use']}\n    note: {src['note']}")
    print("\nRaw corpora belong in data/raw/ (git-ignored, DVC-tracked where licensed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
