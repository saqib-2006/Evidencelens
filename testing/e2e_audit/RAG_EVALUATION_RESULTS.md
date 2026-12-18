# Retrieval and document Q&A

The retrieval path ranks normalized lexical overlap with document-frequency weights. No embeddings, vector database, or separate reranker are implemented in this path. The upload accepts PDFs with extractable text; OCR and document deletion are not implemented. Independent retrieval used two known pages. The expected top page was checked for keyword, paraphrase and typo queries. Comparison required both pages; absence required an empty result.

- retrieve-exact: expected [1]; observed [1] (5 ms).
- retrieve-paraphrase: expected [2]; observed [2] (6 ms).
- retrieve-typo: expected [2]; observed [1] (4 ms).
- retrieve-comparison: expected [1, 2]; observed [1, 2] (6 ms).
- retrieve-absent: expected []; observed [] (5 ms).

BART document Q&A and external comparison are in the [browser results](EXTERNAL_RETRIEVAL_AND_CITATION_RESULTS.md). This is a targeted sample; corpus-scale precision@K and MRR remain unmeasured.
