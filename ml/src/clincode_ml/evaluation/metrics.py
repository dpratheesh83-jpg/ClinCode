"""Pure metric functions — no sklearn dependency.

Adapted from prakashkmb12-afk/ClinCode ``evaluation/metrics.py``, which
used sklearn. The arithmetic is small enough to keep dependency-free so
evaluation runs in the same minimal environment as the demo and tests;
the definitions (exact-match span P/R/F1, macro-F1 accuracy for
assertions) are unchanged.
"""

from __future__ import annotations

from collections import Counter


def _prf(gold: set, pred: set) -> dict:
    tp = len(gold & pred)
    precision = tp / len(pred) if pred else 0.0
    recall = tp / len(gold) if gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "support": len(gold)}


def span_prf(gold: list[tuple], pred: list[tuple]) -> dict:
    """Exact-match (doc, start, end, label) P/R/F1 overall and per label."""
    g, p = set(gold), set(pred)
    labels = sorted({x[-1] for x in g | p})
    return {
        "overall": _prf(g, p),
        "per_label": {
            lab: _prf({x for x in g if x[-1] == lab}, {x for x in p if x[-1] == lab})
            for lab in labels
        },
    }


def code_prf(gold_codes, pred_codes) -> dict:
    """Set-based precision/recall/F1 over predicted vs gold codes."""
    return _prf(set(gold_codes), set(pred_codes))


def assertion_scores(y_true: list[str], y_pred: list[str]) -> dict:
    """Macro-F1 over classes present in gold, per-class F1, support."""
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length")
    labels = sorted(set(y_true))
    per_class: dict[str, float] = {}
    for lab in labels:
        gold = {i for i, y in enumerate(y_true) if y == lab}
        pred = {i for i, y in enumerate(y_pred) if y == lab}
        per_class[lab] = _prf(gold, pred)["f1"]
    macro = sum(per_class.values()) / len(per_class) if per_class else 0.0
    accuracy = (
        sum(1 for a, b in zip(y_true, y_pred) if a == b) / len(y_true) if y_true else 0.0
    )
    return {
        "macro_f1": macro,
        "accuracy": accuracy,
        "per_class": per_class,
        "support": dict(Counter(y_true)),
        "labels": labels,
    }
