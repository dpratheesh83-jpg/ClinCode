"""Document intake — validates and registers a note before processing.

M1 role (all four source projects): accept upload, store original in
object storage (MinIO bucket in docker-compose), register encounter +
offset-stable canonical text in PostgreSQL. This stdlib version performs
the validation + section registration steps and prints the record that
the Postgres/MinIO adapters persist; see docs/architecture.md.

Usage: python -m services.document_intake.src.main <note-file>
       (or PYTHONPATH=.:ml/src python services/document_intake/src/main.py <note-file>)
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ml" / "src"))


def register_note(text: str, encounter_id: str = "demo-encounter") -> dict:
    from clincode_ml.sections import detect_sections

    if not text or not text.strip():
        raise ValueError("empty note cannot be registered")
    sections = detect_sections(text)
    return {
        "encounter_id": encounter_id,
        "char_length": len(text),
        "sections": [
            {"name": s.name, "start": s.start_offset, "end": s.end_offset}
            for s in sections
        ],
        "source_uri": "s3://clinical-documents/ (MinIO adapter persists original here)",
    }


def main() -> int:
    path = sys.argv[1] if len(sys.argv) > 1 else str(ROOT / "data" / "sample_notes" / "demo_pneumonia.txt")
    record = register_note(Path(path).read_text(encoding="utf-8"))
    print(f"registered note from {path}: {len(record['sections'])} sections, "
          f"{record['char_length']} chars")
    print(f"  object store target: {record['source_uri']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
