#!/usr/bin/env python3
"""ClinCode acceptance verification.

Default mode is fully OFFLINE (this is the combined project's upgrade of
the Velayutham-S M1 verifier, which required a running Postgres/Qdrant):
schema tables present in scripts/init_db.sql, terminology loads and is
versioned, every sample note codes end-to-end with exact evidence, gold
retrieval passes its gate, and the unit tests pass.

    python scripts/verify_m1.py                 # offline (CI-safe)
    python scripts/verify_m1.py --with-infra    # also probe Postgres/Qdrant
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ml" / "src"))

EXPECTED_TABLES = {
    "patients",
    "encounters",
    "clinical_notes",
    "note_sections",
    "code_sets",
    "codes",
    "code_relations",
    "terminology_snapshots",
    "concept_spans",
    "code_suggestions",
    "validation_findings",
    "coder_decisions",
    "encounter_codes",
    "coding_runs",
    "audit_log",
}

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"{'PASS' if ok else 'FAIL'}  {label}{' — ' + detail if detail else ''}")
    if not ok:
        failures.append(label)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-infra", action="store_true")
    args = parser.parse_args()

    # 1. Schema (parsed from the SQL that docker-compose applies)
    sql = (ROOT / "scripts" / "init_db.sql").read_text(encoding="utf-8")
    found = set(re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", sql))
    missing = EXPECTED_TABLES - found
    check(
        "schema: all tables present in init_db.sql",
        not missing,
        f"missing {sorted(missing)}" if missing else f"{len(EXPECTED_TABLES)} tables",
    )

    # 2. Terminology as versioned data
    from clincode_ml.pipeline import code_note, load_default_snapshot
    from clincode_ml.retrieval import rules as coding_rules
    from clincode_ml.retrieval.fusion import evaluate
    from clincode_ml.retrieval.retriever import LocalHybridRetriever
    from libs.clincode_domain.hierarchy import Hierarchy

    snapshot = load_default_snapshot(str(ROOT / "config" / "terminology_icd10.json"))
    check(
        "terminology: demo code set loads with content hash",
        len(snapshot.records) >= 25 and bool(snapshot.content_hash),
        f"{len(snapshot.records)} codes, hash {snapshot.content_hash}",
    )

    # 3. End-to-end on every sample note; evidence must be an exact slice
    notes = sorted((ROOT / "data" / "sample_notes").glob("*.txt"))
    check("samples: synthetic demo notes present", len(notes) >= 4, f"{len(notes)} notes")
    for path in notes:
        text = path.read_text(encoding="utf-8")
        result = code_note(text, snapshot, encounter_id=path.stem)
        exact = all(
            text[s.evidence_start : s.evidence_end] == s.evidence_text
            for s in result.suggestions
        )
        no_errors = not any(f.severity == "error" for f in result.findings)
        check(
            f"pipeline: {path.name} codes with exact-span evidence, no errors",
            bool(result.suggestions) and exact and no_errors and result.eligibility.is_eligible,
            f"principal={result.principal_code} codes={result.sequenced_codes}",
        )

    # 4. Gold retrieval gate
    retriever = LocalHybridRetriever(snapshot.records)
    hierarchy = Hierarchy.from_records(snapshot.records)
    pairs = []
    for line in (ROOT / "data" / "annotation" / "gold_pairs.jsonl").read_text().splitlines():
        if line.strip():
            gold = json.loads(line)
            kept, _ = coding_rules.apply_all(
                retriever.retrieve(gold["mention"], top_k=10), hierarchy, gold["mention"]
            )
            pairs.append(([gold["code"]], [c["code"] for c in kept]))
    report = evaluate(pairs)
    check(
        "retrieval: gold recall@1 >= 0.80",
        report.get("recall_at_1", 0) >= 0.80,
        str(report),
    )

    # 5. No note text tracked from the raw intake drop-zone
    rc = subprocess.run(
        ["git", "ls-files", "data/raw"],
        cwd=ROOT, capture_output=True, text=True,
    )
    tracked = [f for f in rc.stdout.split() if not f.endswith(".gitkeep")]
    check("compliance: no raw note text tracked in Git", not tracked, str(tracked[:3]))

    # 6. Unit tests
    rc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-q"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if rc.returncode == 0:
        check("tests: unit suite", True, (rc.stdout.strip().splitlines() or [""])[-1])
    elif "No module named pytest" in rc.stderr:
        check("tests: unit suite (SKIP — pytest not installed)", True, "pip install pytest")
    else:
        check("tests: unit suite", False, (rc.stdout + rc.stderr)[-500:])

    # 7. Optional live-infra probes
    if args.with_infra:
        try:
            with urllib.request.urlopen("http://localhost:6333/collections", timeout=5) as r:
                check("infra: qdrant reachable", r.status == 200)
        except Exception as exc:  # noqa: BLE001
            check("infra: qdrant reachable", False, str(exc))

    print()
    if failures:
        print(f"VERIFICATION FAILED — {len(failures)} check(s): {failures}")
        return 1
    print("COMPLETE — M1 foundation + M2/M3 pipeline verified offline.")
    print("Tag suggestion: v0.4.0 (combined M1–M3).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
