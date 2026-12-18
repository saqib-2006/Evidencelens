# Embedding models

Runtime uses the installed Ollama all-minilm:l6-v2. Offline uses the separately pinned MiniLM ONNX encoder with attention-mask mean pooling and normalization. Different runtime artifacts and numerical paths make the measurements distinct even though dimensions agree. The runtime accepts an optional query prefix; this run used none. Both used the same 500-character chunks with 100-character overlap. The following small comparison is one fixed development paper, without model tuning.

- archived quantized ONNX: 384 dimensions, 102 chunks, 4938 ms for embedding batches, median 11.5 ms embed plus cosine query, 0/5 decisive hits.
- all-minilm:l6-v2: 384 dimensions, 102 chunks, 5824 ms for embedding batches, median 63.5 ms embed plus cosine query, 0/5 decisive hits.

BGE and Nomic were not evaluated. Native service peak RSS and cold-load distributions were not measured.
