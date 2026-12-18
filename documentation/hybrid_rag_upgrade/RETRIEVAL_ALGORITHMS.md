# RETRIEVAL ALGORITHMS

Lexical scores weight normalized term overlap by inverse document frequency and discount unique one-edit corrections. Dense ranking uses cosine similarity. RRF sums 1/(60+rank) over unique occurrences in each channel, with ordinal tie breaks. A vector score orders candidates; it is not entailment or confidence. Cross-encoder reranking is not implemented.
