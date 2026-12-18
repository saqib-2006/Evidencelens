# SECURITY AND ISOLATION REPORT

The server queries SQLite by document ID and authenticated user ID and ignores caller-supplied chunks for a scoped document. Qdrant search/count require the same owner, document, checksum, revision and schema. Returned payloads are checked again and resolved to SQLite. Compose does not publish Qdrant ports. Live multi-user Qdrant testing remains outstanding.
