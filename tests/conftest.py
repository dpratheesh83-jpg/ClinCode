"""Shared fixtures. Path bootstrap mirrors pyproject's pytest pythonpath
so tests also run via plain `python -m pytest` with no install step."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ml" / "src"))


@pytest.fixture(scope="session")
def snapshot():
    from clincode_ml.pipeline import load_default_snapshot

    return load_default_snapshot(str(ROOT / "config" / "terminology_icd10.json"))


@pytest.fixture(scope="session")
def note_texts():
    return {
        p.stem: p.read_text(encoding="utf-8")
        for p in sorted((ROOT / "data" / "sample_notes").glob("*.txt"))
    }
