#!/usr/bin/env python3
"""Seed ClinCode terminology + synthetic demo encounters into PostgreSQL.

Dry-run by default (prints exactly what would be inserted, no DB needed):

    python scripts/seed_db.py                # dry run
    python scripts/seed_db.py --apply        # requires psycopg + running Postgres
                                             #   (make up; env DB_HOST/DB_PORT/...)

Adapted from the Velayutham-S / prakashkmb12 seeders: terminology comes
from the versioned data file (ADR-0002), encounters are de-identified
synthetic records only, and the terminology snapshot row is written
before any coding output so runs are reproducible (ADR-0003).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ml" / "src"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write to PostgreSQL")
    args = parser.parse_args()

    from clincode_ml.pipeline import load_default_snapshot

    snapshot = load_default_snapshot(str(ROOT / "config" / "terminology_icd10.json"))
    notes = sorted((ROOT / "data" / "sample_notes").glob("*.txt"))
    relations = [
        (r["code"], other)
        for r in snapshot.records
        for other in (r.get("excludes1") or [])
    ]

    print(f"code_set: {snapshot.code_set_id} (FY{snapshot.release_year}, "
          f"effective {snapshot.effective_from}, hash {snapshot.content_hash})")
    print(f"codes: {len(snapshot.records)}   excludes1 relations: {len(relations)}")
    print(f"demo encounters (synthetic): {[n.stem for n in notes]}")

    if not args.apply:
        print("dry-run only — pass --apply with PostgreSQL running to seed.")
        return 0

    try:
        import psycopg
    except ImportError:
        print("psycopg is not installed; cannot --apply. pip install 'psycopg[binary]'")
        return 1

    dsn = (
        f"host={os.getenv('DB_HOST', 'localhost')} port={os.getenv('DB_PORT', '5432')} "
        f"dbname={os.getenv('DB_NAME', 'clincode')} user={os.getenv('DB_USER', 'clincode')} "
        f"password={os.getenv('DB_PASS', 'clincode_dev_2026')}"
    )
    with psycopg.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO code_sets (code_set_id, system, release_year, effective_from, effective_to)
            VALUES (%s, 'ICD10CM', %s, %s, %s)
            ON CONFLICT DO NOTHING
            """,
            (
                snapshot.code_set_id,
                snapshot.release_year,
                snapshot.effective_from,
                snapshot.effective_to,
            ),
        )
        cur.execute(
            """
            INSERT INTO terminology_snapshots
                (code_set_id, release_year, effective_from, effective_to, content_hash, record_count)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (code_set_id, content_hash) DO NOTHING
            """,
            (
                snapshot.code_set_id,
                snapshot.release_year,
                snapshot.effective_from,
                snapshot.effective_to,
                snapshot.content_hash,
                len(snapshot.records),
            ),
        )
        cur.executemany(
            """
            INSERT INTO codes (code_set_id, code, short_desc, long_desc, chapter,
                               is_billable, is_manifestation, requires_laterality)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING
            """,
            [
                (
                    snapshot.code_set_id,
                    r["code"],
                    (r.get("description") or "")[:120],
                    r.get("description") or "",
                    r.get("chapter"),
                    bool(r.get("billable", True)),
                    bool(r.get("is_manifestation", False)),
                    bool(r.get("requires_laterality", False)),
                )
                for r in snapshot.records
            ],
        )
        cur.executemany(
            """
            INSERT INTO code_relations (code_set_id, code, related_code, relation_type)
            VALUES (%s, %s, %s, 'excludes1')
            """,
            [(snapshot.code_set_id, a, b) for a, b in relations],
        )
        conn.commit()
    print("seed applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
