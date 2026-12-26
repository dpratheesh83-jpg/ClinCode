"""NLP extraction worker — sections -> spans + assertions.

Runs the deterministic baseline extractor (``clincode_ml.ner`` +
``clincode_ml.assertion``). The trained M2 token-classification NER and
assertion classifier plug in behind the same ``Mention`` contract; see
docs/architecture.md ("swapping a baseline for a trained model").
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ml" / "src"))


def extract(text: str, note_id: str = "demo-note") -> list[dict]:
    from clincode_ml.ner.extractor import DictionaryExtractor
    from clincode_ml.pipeline import load_default_snapshot
    from clincode_ml.sections import detect_sections

    snapshot = load_default_snapshot(str(ROOT / "config" / "terminology_icd10.json"))
    mentions = DictionaryExtractor(snapshot.records).extract(
        text, note_id, detect_sections(text)
    )
    return [
        {
            "start": m.span.start_offset,
            "end": m.span.end_offset,
            "text": m.span.surface_text,
            "concept_type": m.span.concept_type,
            "assertion": m.span.assertion,
            "section": m.span.section,
            "mapped_code": m.code,
        }
        for m in mentions
    ]


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "data" / "sample_notes" / "demo_sepsis.txt")
    for span in extract(Path(path).read_text(encoding="utf-8")):
        print(f"{span['assertion']:<12} [{span['section'] or '-'}] {span['text']!r} -> {span['mapped_code']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
