"""Validation agent — deterministic coding-rule checks (pure code).

Wraps ``libs.clincode_domain.RuleSet`` + compliance scoring. Runs as a
one-shot check over a JSON code list, exactly as the pipeline runs it
after suggestion:

    python services/validation_agent/src/main.py '{"codes":[["E11.9","Type 2 diabetes"]],"principal":"E11.9"}'
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ml" / "src"))


def validate(payload: dict) -> list[dict]:
    from clincode_ml.pipeline import load_default_snapshot
    from libs.clincode_domain.codes import Code, RuleSet

    snapshot = load_default_snapshot(str(ROOT / "config" / "terminology_icd10.json"))
    by_code = {c.code: c for c in snapshot.codes()}
    requested = payload.get("codes") or []
    codes = [
        by_code.get(item[0], Code(item[0], item[1] if len(item) > 1 else ""))
        for item in requested
    ]
    rule_set = RuleSet(
        excludes1=snapshot.excludes1_pairs(),
        manifestation_codes=snapshot.manifestation_codes(),
    )
    return [
        {"rule_code": f.rule_code, "severity": f.severity, "message": f.message}
        for f in rule_set.validate_set(codes, payload.get("principal"))
    ]


def main() -> int:
    payload = json.loads(
        sys.argv[1]
        if len(sys.argv) > 1
        else '{"codes":[["E11.22","Type 2 diabetes mellitus with diabetic chronic kidney disease"],["I10","Essential hypertension"]],"principal":"E11.22"}'
    )
    for finding in validate(payload):
        print(finding)
    if not validate(payload):
        print("no findings — code set is structurally valid")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
