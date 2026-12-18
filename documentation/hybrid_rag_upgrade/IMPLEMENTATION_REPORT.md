# IMPLEMENTATION REPORT

main.py binds the authenticated owner, integrates rankings into Q&A and Analyzer, and schedules indexing after SQLite commit. hybrid_retrieval.py owns embeddings, filtered queries and RRF. Analyzer.jsx and main.jsx send saved IDs. Existing inline requests continue to use lexical retrieval. scripts/reindex_documents.py provides bulk retry. Source claims still pass through existing deterministic/model checks.
