# Native Qdrant server validation

Used the [official Windows release](https://github.com/qdrant/qdrant/releases/tag/v1.20.4) bound to loopback. Docker and WSL were unavailable. Test used a temporary SQLite library and storage path, with the configured live Ollama embeddings.

- upload_index_ms: 6722
- indexed_chunks: 2
- migration_repeated_without_duplicates: True
- server_retrieval_and_isolation: True
- partial_repair_and_stale_filter: True
- lexical_during_outage: True
- persistent_restart: True
- embedding_dimensions: 384

The first cold upload exceeded the original 12-second timeout and left SQLite available. The warmed rerun succeeded. The code now permits a configurable embedding read timeout (45 seconds default), with a short connection timeout. Production Docker startup and large-library load remain unverified.

The second native run also passed authenticated PDF answer and Analyzer positive controls, with both page citations pointing to page 1 of the stored PDF. See live-qdrant-workflows.json. All 87 fresh regression tests passed after the timeout change.
