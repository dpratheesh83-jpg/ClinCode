#!/usr/bin/env python3
"""Run the ClinCode pipeline on a note — no Docker, no models, no DB.

Usage:
    python scripts/run_demo.py                      # all sample notes
    python scripts/run_demo.py data/sample_notes/demo_sepsis.txt
    python scripts/run_demo.py --json data/sample_notes/demo_sepsis.txt
    python scripts/run_demo.py --gold-eval          # retrieval vs gold set
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ml" / "src"))


def _print_result(result) -> None:
    print(f"\nEncounter {result.encounter_id}  [{result.code_set_id} ..{result.terminology_hash}]")
    print(f"  eligible: {result.eligibility.is_eligible}  principal: {result.principal_code}")
    print(f"  sequenced codes: {result.sequenced_codes}")
    print("  spans:")
    for m in result.mentions:
        flag = "CODEABLE" if m.span.is_codeable else "skip"
        print(
            f"    [{flag:<8}] {m.span.assertion:<12} {m.span.section or '-':<18} "
            f"{m.span.surface_text!r} -> {m.code or '(no ICD code)'}"
        )
    print("  suggestions (each carries its evidence span):")
    for s in result.suggestions:
        print(f"    {s.rank}. {s.code:<10} {s.confidence:.2f}  evidence={s.evidence_text!r}")
    if result.findings:
        print("  findings:")
        for f in result.findings:
            print(f"    [{f.severity}] {f.rule_code}: {f.message}")
    if result.compliance:
        c = result.compliance
        print(
            f"  completeness: overall={c.overall_score} "
            f"(evidence={c.evidence_score}, specificity={c.specificity_score}, "
            f"validity={c.validity_score})"
        )
    for dropped in result.dropped_candidates:
        if dropped.get("excluded_by"):
            print(
                f"  dropped: {dropped.get('code')} "
                f"(Excludes1 conflict with {dropped.get('excluded_by')})"
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("note", nargs="?", help="note text file (default: all samples)")
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument("--gold-eval", action="store_true", help="evaluate retrieval on gold set")
    args = parser.parse_args()

    from clincode_ml.pipeline import code_note, load_default_snapshot
    from libs.clincode_domain.hierarchy import Hierarchy
    from clincode_ml.retrieval import rules as coding_rules
    from clincode_ml.retrieval.fusion import evaluate
    from clincode_ml.retrieval.retriever import LocalHybridRetriever

    snapshot = load_default_snapshot(str(ROOT / "config" / "terminology_icd10.json"))

    if args.gold_eval:
        retriever = LocalHybridRetriever(snapshot.records)
        hierarchy = Hierarchy.from_records(snapshot.records)
        pairs = []
        for line in (ROOT / "data" / "annotation" / "gold_pairs.jsonl").read_text().splitlines():
            if not line.strip():
                continue
            gold = json.loads(line)
            candidates = retriever.retrieve(gold["mention"], top_k=10)
            kept, _ = coding_rules.apply_all(candidates, hierarchy, gold["mention"])
            pairs.append(([gold["code"]], [c["code"] for c in kept]))
        report = evaluate(pairs)
        print(json.dumps(report, indent=2) if args.json else f"gold retrieval: {report}")
        return 0

    if args.note:
        paths = [Path(args.note)]
    else:
        paths = sorted((ROOT / "data" / "sample_notes").glob("*.txt"))

    results = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        results.append(code_note(text, snapshot, encounter_id=path.stem, note_id=path.stem))

    if args.json:
        print(json.dumps([r.to_dict() for r in results], indent=2, default=str))
    else:
        for result in results:
            _print_result(result)
        print("\nNote: synthetic demo data only — suggestions require human coder review.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
