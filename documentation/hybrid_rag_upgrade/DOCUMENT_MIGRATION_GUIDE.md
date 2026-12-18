# DOCUMENT MIGRATION GUIDE

Set EVIDENCELENS_AUTH_DB to the intended database and configure Qdrant and Ollama. Run python scripts/reindex_documents.py. It reads SQLite in read-only mode, emits progress counts, filters by checksum and revision, and safely repeats deterministic point upserts after partial writes. Use SQLite's backup facility for a consistent copy. Roll back by restoring lexical mode; no change to document IDs or SQLite schema is required.
