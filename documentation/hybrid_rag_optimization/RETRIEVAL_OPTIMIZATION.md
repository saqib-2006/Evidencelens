# Retrieval optimization

Preserving the first exact lexical candidate improved the measured MiniLM variant slightly over unconstrained reranking. No reranker is enabled in production. The offline variant uses exact cosine; the real Qdrant test instead exercises the existing filtered retrieval pipeline with Ollama embeddings. The only runtime change here separates embedding timeout from Qdrant HTTP timeout. No frozen label or SQLite schema changed.
