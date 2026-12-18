# PERFORMANCE BENCHMARK

Offline exact-cosine experiment: four PDF embedding batches took approximately 1.26–4.70 seconds per PDF, with 593.9 MiB peak process working set. Per-query latency is recorded in metrics.csv. These figures exclude Qdrant storage/indexing, Ollama and generation. Real index storage and end-to-end RAM were not measured.
