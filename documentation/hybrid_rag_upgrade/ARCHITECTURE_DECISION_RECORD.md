# ARCHITECTURE DECISION RECORD

Use SQLite as the source of truth and Qdrant as a rebuildable index. Reuse Ollama’s HTTP embedding API to avoid adding native Python packages on Python 3.14. Keep lexical default because the unchanged frozen evaluation favored it. A cross-encoder is deferred until paired quality and CPU measurements show a benefit.
