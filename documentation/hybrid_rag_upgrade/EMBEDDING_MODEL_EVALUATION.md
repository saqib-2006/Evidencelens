# EMBEDDING MODEL EVALUATION

Runtime candidate is Ollama all-minilm:l6-v2, separate from Qwen generation. The local exact-cosine evaluation instead uses the archived quantized ONNX all-MiniLM-L6-v2. The latter is 384-dimensional. The Ollama artifact was not independently benchmarked. BGE-small and the MS MARCO reranker were not measured. See the [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and [Ollama integration](https://qdrant.tech/documentation/embeddings/ollama/).
