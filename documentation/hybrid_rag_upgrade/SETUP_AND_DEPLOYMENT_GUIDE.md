# SETUP AND DEPLOYMENT GUIDE

Run Ollama and pull all-minilm:l6-v2 for the experimental path. Set EVIDENCELENS_QDRANT_URL to the private service; choose EVIDENCELENS_RETRIEVAL=hybrid or vector and optionally configure EVIDENCELENS_COLLECTION, EVIDENCELENS_EMBED_MODEL, EVIDENCELENS_EMBED_REVISION, EVIDENCELENS_EMBED_BATCH and EVIDENCELENS_QUERY_PREFIX. Use a new collection if dimensions change. In Compose, start the existing stack and run docker compose exec ollama ollama pull all-minilm:l6-v2. Compose/Qdrant startup remains unverified on this host. Roll back with EVIDENCELENS_RETRIEVAL=lexical.

## Optimization follow-up
Native Windows Qdrant passed isolated index, recovery and ownership checks. The optional EVIDENCELENS_EMBED_TIMEOUT sets the Ollama /api/embed timeout in seconds (default 45, with a separate 3-second connection limit). The cross-encoder study kept lexical as default. See [the optimization report](../hybrid_rag_optimization/FINAL_RECOMMENDATION.md).
