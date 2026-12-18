# Frozen retrieval-only comparison

| Mode | Decisive queries | Hit@4 | Precision@4 | Recall@4 | MRR@4 | Median ms |
|---|---:|---:|---:|---:|---:|---:|
| lexical | 20 | 1.0 | 0.3 | 1.0 | 0.733 | 15.435 |
| vector | 20 | 0.5 | 0.138 | 0.458 | 0.271 | 3.943 |
| hybrid | 20 | 0.9 | 0.263 | 0.875 | 0.529 | 19.554 |

24 claims from four unchanged PDFs; 20 have labeled anchor chunks. Exact cosine uses the archived quantized MiniLM ONNX model. This isolates ranking and is not a Qdrant, Ollama embedding service, answer generation, or citation correctness benchmark. A chunk is relevant only if its labeled page and anchor match. NDCG and reranker were not measured.
