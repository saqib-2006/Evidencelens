# Application evaluation

Live Qwen3:4B with the selected offline candidate ranker: 12/24 correct, Macro-F1 50.5%, citation precision 39.4%, recall 35.0%, false refusal 45.0%. This run routes the experiment ranker into the real Analyzer and is separate from the native Qdrant test.

The previous lexical application baseline was 12/24 accuracy, 50.5% macro-F1, 34.3% precision and 40% recall. Native Qdrant validated authenticated API retrieval, persistence and fallback, not browser rendering or exhaustive inference load.

The first paired-load attempt returned Ollama HTTP 503 for two paper batches. Its complete output is retained as analyzer-overlap-attempt.json. Retrying only those batches with the external worker paused yielded zero failed batches. Recorded median PDF-batch time was 66.91 seconds across the combined runs, so this timing is not an isolated before/after speedup. Both controlled conflicts remained unresolved with both labeled sides cited.
