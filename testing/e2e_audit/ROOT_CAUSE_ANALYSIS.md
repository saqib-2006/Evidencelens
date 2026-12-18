# Root cause analysis

- **EL-001 confirmed.** [Answer route](../../main.py#L392) performs PDF retrieval and quote validation before its external call at line 435. Both insufficiency exits bypass the toggle. The verifier checks drafted claims and supplies no answer-generation path for the original question.
- **EL-002 confirmed at route level.** The same route reviews the full user question against PDF passages and treats lack of a validated answer as terminal. Mixed questions return no partial answer in the observed case. Query decomposition and per-subquestion evidence routing are absent from this branch.
- **EL-007 confirmed.** The generated wording not mentioned in this passage falls outside the absence-detection pattern at main.py:423–432. The page 5 quote contains unrelated model evaluation text. The wording is nevertheless passed as an external fact at line 438.
- **EL-003 observed.** Exact and paraphrase controls found the expected page. The typo case surfaced the wrong first page. Retrieval scores overlapping normalized terms, lacks typo-tolerant or embedding retrieval, and ties preserve earlier chunks. Both chunks overlap the surviving query term in this test.

Extraction, citation validation, and semantic decisions are distinct. Inspect per-row gold anchors and raw predictions before attributing a frozen error to retrieval.
