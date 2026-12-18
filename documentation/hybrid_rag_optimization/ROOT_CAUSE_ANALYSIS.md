# Root cause analysis

Both frozen misses had their exact anchors in lexical position 3, outside dense top 4. RRF promoted overlapping or higher-ranked single-channel candidates. This is an observed candidate-cutoff and fusion failure. Semantic relevance is not a table-row or exact-entity guarantee.

## 1512.03385-04

The single ResNet-152 row in Table 3 reports 3.57 percent top-five ImageNet validation error.

Gold: [{'document': '1512.03385', 'page': 6, 'anchor': '21.43 5.71', 'relationship': 'contradicted'}]; chunk IDs [61]. Lexical: [75, 62, 61, 63, 138, 54, 55, 1]. Dense: [54, 63, 62, 55, 61, 53, 137, 59]; aligned cosine [0.6027, 0.5931, 0.584, 0.5805, 0.5405, 0.5376, 0.536, 0.5253]. Hybrid ordinal/RRF: [(62, 0.032002), (63, 0.031754), (54, 0.016393), (75, 0.016393)]. The top-four ranks displaced the labeled chunk. Lawful alternate excerpts can be relevant even without the exact frozen anchor.

## 2005.11401-01

The original RAG system uses a dense index of Wikipedia for retrieval.

Gold: [{'document': '2005.11401', 'page': 1, 'anchor': 'dense vector index of Wikipedia', 'relationship': 'supported'}]; chunk IDs [3]. Lexical: [10, 19, 3, 70, 48, 49, 169, 33]. Dense: [92, 48, 69, 78, 160, 93, 176, 3]; aligned cosine [0.6374, 0.6202, 0.5981, 0.5958, 0.5944, 0.5689, 0.5562, 0.5559]. Hybrid ordinal/RRF: [(10, 0.016393), (92, 0.016393), (19, 0.016129), (48, 0.016129)]. The top-four ranks displaced the labeled chunk. Lawful alternate excerpts can be relevant even without the exact frozen anchor.
