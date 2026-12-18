# VECTOR DATABASE SCHEMA

Cosine collection, dimensions verified against embedding output on write. Point UUID derives from owner, document ID, chunk fingerprint, revision and chunk ordinal. Payload stores owner, document ID, physical page, ordinal, chunk-and-page fingerprint, model revision and schema version. Original PDF and chunk text are resolved from SQLite. No payload index or custom HNSW parameters were configured. Offsets and original PDF-byte checksums are not captured by this implementation. Old revisions remain in storage until explicitly retired.
