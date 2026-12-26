# ADR-0006: Hybrid retrieval (BM25 + dense) fused with RRF, then rules

**Status:** Accepted (from prakashkmb12-afk/ClinCode M3)

## Context
Code descriptions are short text; neither keyword search alone (misses
paraphrases) nor embeddings alone (weak on exact terminology) is enough,
and their scores are on incomparable scales.

## Decision
Retrieve with BM25 (sparse, deterministic) and a dense/lexical ranker,
fuse with Reciprocal Rank Fusion (rank-based, no retuned constants),
then apply the coding-rules chain. The offline implementation fuses
BM25 + a lexical synonym ranker; the production path swaps in Qdrant
dense vectors + an ONNX cross-encoder reranker behind the same contract.

## Consequences
- A code found by both retrievers outranks a single-retriever winner.
- Evaluation reports recall@1 (coder-visible) and recall@20 (reranker-fixable).
- Rules, not scores, guarantee billability and Excludes1 correctness.
