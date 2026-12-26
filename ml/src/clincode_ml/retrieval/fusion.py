"""Reciprocal Rank Fusion and retrieval metrics.

Adapted from prakashkmb12-afk/ClinCode ``retrieval/fusion.py``: RRF is
used instead of score addition because BM25 weights and any dense cosine
are on incomparable scales — RRF only uses rank, so no constant needs
retuning when either side changes.
"""

from __future__ import annotations

RRF_K = 60


def rrf(ranked_lists: dict, k: int = RRF_K, weights: dict | None = None) -> list[tuple]:
    """{source: [code, ... best first]} -> [(code, score), ...] best first.

    A code found by both sources outranks one found by a single source
    even when that single source ranked it first — the point of running
    two retrievers.
    """
    weights = weights or {}
    scores: dict[str, float] = {}
    for source, codes in ranked_lists.items():
        w = weights.get(source, 1.0)
        for rank, code in enumerate(codes):
            scores[code] = scores.get(code, 0.0) + w / (k + rank + 1)
    return sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))


def recall_at_k(gold: list[str], ranked: list[str], k: int = 5) -> float:
    if not gold:
        return 0.0
    top = set(ranked[:k])
    return len([g for g in gold if g in top]) / len(gold)


def mrr(gold: list[str], ranked: list[str]) -> float:
    gold_set = set(gold)
    for i, code in enumerate(ranked):
        if code in gold_set:
            return 1.0 / (i + 1)
    return 0.0


def evaluate(pairs, k: int = 5) -> dict:
    """pairs: [(gold_codes, ranked_codes)]. recall@1/5/20 + MRR together:
    recall@20 is what a reranker can still fix; recall@5 is what the
    coder actually sees."""
    if not pairs:
        return {"n": 0}
    out = {"n": len(pairs)}
    for kk in (1, k, 20):
        out[f"recall_at_{kk}"] = sum(recall_at_k(g, r, kk) for g, r in pairs) / len(pairs)
    out["mrr"] = sum(mrr(g, r) for g, r in pairs) / len(pairs)
    return out
