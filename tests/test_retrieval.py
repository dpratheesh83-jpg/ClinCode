"""Retrieval tests: BM25 ranking, RRF fusion (both-source wins),
recall/MRR, and the gold mention->code gate."""

import json
from pathlib import Path

from clincode_ml.evaluation.metrics import assertion_scores, code_prf, span_prf
from clincode_ml.retrieval import rules as coding_rules
from clincode_ml.retrieval.fusion import evaluate, mrr, recall_at_k, rrf
from clincode_ml.retrieval.retriever import LocalHybridRetriever
from clincode_ml.retrieval.sparse import Bm25
from libs.clincode_domain.hierarchy import Hierarchy

ROOT = Path(__file__).resolve().parents[1]


def test_bm25_ranks_exact_description_first():
    bm25 = Bm25().fit(
        [
            "Type 2 diabetes mellitus without complications",
            "Essential hypertension",
            "Pneumonia unspecified organism",
        ]
    )
    scores = {
        doc: bm25.score("type 2 diabetes mellitus", doc)
        for doc in [
            "Type 2 diabetes mellitus without complications",
            "Essential hypertension",
            "Pneumonia unspecified organism",
        ]
    }
    assert max(scores, key=scores.get) == "Type 2 diabetes mellitus without complications"


def test_rrf_both_sources_beat_single_source_winner():
    # "B" is ranked first by source2 only; "A" is second in both -> A wins.
    fused = rrf({"s1": ["A", "C"], "s2": ["B", "A"]})
    assert fused[0][0] == "A"


def test_recall_and_mrr_definitions():
    assert recall_at_k(["E11.9"], ["I10", "E11.9"], k=2) == 1.0
    assert recall_at_k(["E11.9"], ["I10", "E11.9"], k=1) == 0.0
    assert mrr(["E11.9"], ["I10", "E11.9"]) == 0.5


def test_local_retriever_top1_for_exact_synonym(snapshot):
    retriever = LocalHybridRetriever(snapshot.records)
    top = retriever.retrieve("migraine without aura")[0]
    assert top["code"] == "G43.009"
    assert top["lexical_score"] == 1.0


def test_gold_retrieval_gate(snapshot):
    retriever = LocalHybridRetriever(snapshot.records)
    hierarchy = Hierarchy.from_records(snapshot.records)
    pairs = []
    for line in (ROOT / "data" / "annotation" / "gold_pairs.jsonl").read_text().splitlines():
        if not line.strip():
            continue
        gold = json.loads(line)
        kept, _ = coding_rules.apply_all(
            retriever.retrieve(gold["mention"], top_k=10), hierarchy, gold["mention"]
        )
        pairs.append(([gold["code"]], [c["code"] for c in kept]))
    report = evaluate(pairs)
    assert report["n"] >= 15
    assert report["recall_at_1"] >= 0.80
    assert report["recall_at_5"] >= 0.90


def test_span_prf_exact_match():
    gold = [("d1", 0, 5, "condition"), ("d1", 10, 15, "condition")]
    pred = [("d1", 0, 5, "condition"), ("d1", 20, 25, "condition")]
    report = span_prf(gold, pred)
    assert report["overall"]["precision"] == 0.5
    assert report["overall"]["recall"] == 0.5
    assert report["overall"]["f1"] == 0.5


def test_code_prf_and_assertion_scores():
    assert code_prf(["I10", "E11.9"], ["I10"])["recall"] == 0.5
    scores = assertion_scores(
        ["present", "absent", "present"], ["present", "present", "present"]
    )
    assert scores["accuracy"] == 2 / 3
    assert scores["per_class"]["present"] > 0
