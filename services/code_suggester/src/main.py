"""Code suggester — hybrid retrieval + coding-rule post-processing.

Offline path (this repo): BM25 + lexical synonym rankers fused with RRF
(``clincode_ml.retrieval.retriever.LocalHybridRetriever``), then the M3
rules chain. Production path: the same RRF fusion over Qdrant dense
(ONNX embedder) + BM25 sparse vectors with a cross-encoder reranker
(prakashkmb12 M3) — only the retriever class is swapped; rules,
pipeline, API, and tests are unchanged.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "ml" / "src"))


def suggest(mention: str, context: str = "", top_k: int = 5) -> list[dict]:
    from clincode_ml.pipeline import load_default_snapshot
    from clincode_ml.retrieval import rules as coding_rules
    from clincode_ml.retrieval.retriever import LocalHybridRetriever
    from libs.clincode_domain.hierarchy import Hierarchy

    snapshot = load_default_snapshot(str(ROOT / "config" / "terminology_icd10.json"))
    hierarchy = Hierarchy.from_records(snapshot.records)
    candidates = LocalHybridRetriever(snapshot.records).retrieve(mention, context, top_k=10)
    kept, info = coding_rules.apply_all(candidates, hierarchy, mention, context)
    return kept[:top_k] + [
        {"code": d["code"], "dropped": True, "notes": d.get("notes", [])}
        for d in info["dropped"]
        if d.get("excluded_by")
    ]


def main() -> int:
    mention = " ".join(sys.argv[1:]) or "type 2 diabetes mellitus with diabetic chronic kidney disease"
    for cand in suggest(mention):
        print(cand)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
