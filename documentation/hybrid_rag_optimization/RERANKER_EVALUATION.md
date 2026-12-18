# Reranker evaluation

Used the pinned Apache-2.0 [MS MARCO MiniLM-L6-v2 AVX2 ONNX checkpoint](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/233902d25c440f23af6f7d6e94d2946bac0bee0a/onnx) with four CPU threads and pair inputs bounded to 384 tokens. The first development sweep chose 8 over 12 or 20 candidates. The extended selector maximized development hit@4, then MRR, then lower latency, and selected **preserve-1**. This protects the first lexical hit while reranking the remaining union. Parameters were fixed before the respective frozen reruns.

| Variant | Hit@4 | Recall@4 | Precision@4 | MRR@4 | Median ms |
|---|---:|---:|---:|---:|---:|
| lexical | 0.967 | 0.975 | 0.325 | 0.903 | 57.869 |
| vector | 0.200 | 0.150 | 0.050 | 0.133 | 67.342 |
| hybrid | 0.933 | 0.925 | 0.308 | 0.769 | 67.377 |
| weighted-2 | 0.900 | 0.900 | 0.300 | 0.703 | 67.384 |
| weighted-4 | 0.900 | 0.900 | 0.300 | 0.736 | 67.364 |
| preserve-1 | 0.933 | 0.875 | 0.292 | 0.900 | 415.870 |
| preserve-2 | 0.933 | 0.925 | 0.308 | 0.894 | 407.913 |
| rerank-8 | 0.900 | 0.825 | 0.275 | 0.750 | 395.599 |
| lexical-reranked | 0.933 | 0.900 | 0.300 | 0.767 | 432.884 |

Scores order relevance and cannot establish entailment.
