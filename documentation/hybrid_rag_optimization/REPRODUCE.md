
## Reproducibility notes

The archived scripts expect the workspace root as their current directory and the project checkout as their first argument. They use outputs/minilm-rerank for results, work/benchmark_pdfs for the existing pinned PDF files, work/semantic-lab for the pre-existing ONNX lab, and work/ms-marco-minilm for the downloaded cross-encoder. Set PYTHONPATH to the semantic lab's packages directory. Run benchmark.py first, benchmark_extended.py for the preservation grid, and weighted.py for the development-selected weighted RRF comparison. Run analyzer_live.py with local Ollama serving Qwen3:4B. Run challenge.py after fetching the official RFC 8259 text from the RFC Editor. Live Qdrant validation uses live_qdrant.py and the official Windows archive unpacked under outputs/minilm-rerank/qdrant.

Cross-encoder model SHA-256: C80A8B34256EA453093D612E3AC48D3D965A0C0A48C7906709AF8B8E28461BF9. Qdrant Windows zip SHA-256: ED34C8209086A91829E1315BB8771611ADA1EA6AC92D5A3D81630DAD3E33D0A0. The fresh regression suite passed 87 tests after the timeout change. No generation or external-provider result was used to tune ranking.
