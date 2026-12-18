# HYBRID RAG ARCHITECTURE

~~~mermaid
flowchart LR
 Upload --> SQLite[(SQLite owner and page records)]
 SQLite --> Embed[Batch Ollama embeddings]
 Embed --> Qdrant[(Private Qdrant)]
 Question --> Scope[Authenticated owner lookup]
 Scope --> Lex[Lexical ranking]
 Scope --> Qdrant
 Lex --> Fusion[RRF]
 Qdrant --> Fusion
 Fusion --> Resolve[SQLite chunk text and page]
 Resolve --> Verify[Existing answer and claim checks]
 Verify --> UI[PDF or separately marked external evidence]
 ~~~
Existing uploads are lazily indexed in vector-enabled mode; new commits queue best-effort indexing. The Analyzer uses the same ranker per authorized reference.
