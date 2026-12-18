# Frozen benchmark

Same 24 claims, four PDFs and 20 decisive cases. Manifest SHA-256: 8c5addcf307131713bd81894443778276c1610c2ac11e4e9af26cd3a0d31fc30. Gold-anchor chunk matching uses the labeled page and exact normalized anchor. Precision and recall are micro-averages across decisive cases. Query latencies include ONNX embedding, exact search and reranking where applicable, under concurrent workloads. Peak benchmark process working set: 1088.8 MiB. This table does not measure citations emitted by the Analyzer.

| Variant | Hit@4 | Recall@4 | Precision@4 | MRR@4 | Median ms |
|---|---:|---:|---:|---:|---:|
| lexical | 1.000 | 1.000 | 0.300 | 0.733 | 55.507 |
| vector | 0.500 | 0.458 | 0.138 | 0.271 | 65.453 |
| hybrid | 0.900 | 0.875 | 0.263 | 0.529 | 65.488 |
| rerank-8 | 1.000 | 0.958 | 0.287 | 0.713 | 449.542 |
| lexical-reranked | 1.000 | 0.958 | 0.287 | 0.700 | 444.194 |
| preserve-1 | 1.000 | 0.958 | 0.287 | 0.721 | 428.734 |
| weighted-4 | 0.900 | 0.833 | 0.250 | 0.658 | 62.196 |

Section-level independent RFC 8259 challenge hits: lexical 10/11, selected 11/11. The twelfth case has no expected evidence. Section hits are coarser than PDF anchor matching.

