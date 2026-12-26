"""Offline hybrid retrieval over a terminology snapshot.

Production shape (prakashkmb12 M3, ``HybridRetriever``): dense ONNX
embeddings + BM25 sparse vectors in Qdrant, fused with RRF, then a
cross-encoder reranker. That path needs model artifacts and a running
Qdrant, so this repo ships the same *contract* with two dependency-free
rankers that run anywhere:

  1. BM25 over code descriptions + synonyms (``sparse.Bm25``);
  2. a lexical synonym ranker (exact phrase > phrase containment >
     token overlap) — standing in for the dense retriever.

They are fused with RRF exactly as in production, then calibrated to a
0–1 confidence so the M3 coding rules (``rules.apply_all``) operate on
the same score scale they were designed for. ``services/code_suggester``
documents the Qdrant/ONNX swap-in point; nothing downstream changes.
"""

from __future__ import annotations

from libs.clincode_domain.hierarchy import Hierarchy

from . import sparse
from .fusion import rrf


def _doc_text(record: dict) -> str:
    return " ".join([record.get("description", ""), *(record.get("synonyms") or [])])


def _lexical_score(mention: str, record: dict) -> float:
    low = mention.lower().strip()
    synonyms = [s.lower() for s in (record.get("synonyms") or [])]
    desc = (record.get("description") or "").lower()
    if low in synonyms:
        return 1.0
    if low in desc:
        return 0.9
    best = 0.0
    for text in [*synonyms, desc]:
        if low and low in text:
            best = max(best, 0.8)
        elif text and text in low:
            best = max(best, 0.7)
    m_tokens = set(sparse.tokenize(mention))
    d_tokens = set(sparse.tokenize(_doc_text(record)))
    if m_tokens and d_tokens:
        best = max(best, len(m_tokens & d_tokens) / len(m_tokens | d_tokens))
    return best


class LocalHybridRetriever:
    def __init__(self, records):
        self.records = [dict(r) for r in records]
        self.by_code = {r["code"]: r for r in self.records}
        self.doc_texts = {r["code"]: _doc_text(r) for r in self.records}
        self.bm25 = sparse.Bm25().fit(self.doc_texts.values())
        self.hierarchy = Hierarchy.from_records(self.records)

    def retrieve(self, mention: str, context: str = "", top_k: int = 20) -> list[dict]:
        query = f"{mention} {context}".strip()

        bm25_scored = sorted(
            ((self.bm25.score(query, text), code) for code, text in self.doc_texts.items()),
            key=lambda kv: (-kv[0], kv[1]),
        )
        lexical_scored = sorted(
            ((_lexical_score(mention, rec), rec["code"]) for rec in self.records),
            key=lambda kv: (-kv[0], kv[1]),
        )
        bm25_ranked = [c for s, c in bm25_scored if s > 0]
        lexical_ranked = [c for s, c in lexical_scored if s > 0]

        fused = rrf({"bm25": bm25_ranked, "lexical": lexical_ranked})
        if not fused:
            return []
        max_raw = fused[0][1]
        lexical_by_code = {code: score for score, code in lexical_scored}

        out: list[dict] = []
        for code, raw in fused[:top_k]:
            rec = self.by_code[code]
            # Calibrate RRF (tiny values) onto 0..1, with an exact-phrase boost.
            confidence = 0.85 * (raw / max_raw) + 0.15 * lexical_by_code.get(code, 0.0)
            confidence = max(0.0, min(0.99, confidence))
            out.append(
                {
                    "code": code,
                    "description": rec.get("description", ""),
                    "score": confidence,
                    "retriever_score": float(raw),
                    "billable": bool(rec.get("billable", True)),
                    "lexical_score": lexical_by_code.get(code, 0.0),
                    "bm25_rank": bm25_ranked.index(code) + 1 if code in bm25_ranked else None,
                    "lexical_rank": lexical_ranked.index(code) + 1 if code in lexical_ranked else None,
                    "query": query,
                }
            )
        return sorted(out, key=lambda c: -c["score"])
