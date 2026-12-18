# External retrieval and citation results

**FAIL: external-grounded Q&A.** The toggle verifies drafted PDF claims and cannot retrieve an answer for a question lacking a validated PDF citation. One reply incorrectly rated itself answered and sent a refusal for claim verification, yielding two unrelated links. The API branch returns before provider calls. [Source](../../main.py#L392).

31 externally answerable questions returned a browser API response, including 20 selected before execution for having zero lexical hits. The latter cohort isolates the no-hit path and is intentionally not representative of typical questions. Trigger success counts observed provider verification in the response per eligible question: 1/31 (3.2%). False refusal counts eligible questions returning insufficient evidence: 29/31 (93.5%). Externally grounded accuracy: 0/31 (0.0%).
The one external call verified a misleading PDF-derived refusal rather than the question. Both returned Wikipedia citations were irrelevant to the requested answer. Citation completeness for the required external answers is 0/31 (0.0%). [Q&A source checks](evidence/qa-external-content.json). A controlled UI replay of the captured live response confirmed both links rendered and opened; see [browser replay](evidence/qa-citation-ui-replay.json) and [screenshot](screenshots/qa-irrelevant-citations.png).

Browser question latency: n=34, min 0.083s, median 0.159s, mean 25.086s, p95 121.808s, max 158.473s.

| Case | Question | Expected | Actual | PDF citations | External links | ms |
|---|---|---|---|---:|---:|---:|
| doc | What two model components does BART combine? | bidirectional encoder and autoregressive decoder | BART pre-trains a model combining Bidirectional and Auto-Regressive Transformers. [p. 1] | 1 | 0 | 20080 |
| mixed | What two model components does BART combine, and who was first to walk on the Moon? | bidirectional encoder, autoregressive decoder, Neil Armstrong | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 55563 |
| moon | Who was the first person to walk on the Moon? | Neil Armstrong | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 158473 |
| recent | What was the release date of Python 3.14.0? | October 7, 2025 | Local Ollama model is unavailable | 0 | 0 | 121362 |
| disabled | Who was the first person to walk on the Moon? | document insufficiency | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 121808 |
| capital | What is the capital of Japan? | Tokyo | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 272 |
| ocean | What is the world's largest ocean? | Pacific Ocean | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 101228 |
| chemical | What is the chemical symbol for gold? | Au | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 97046 |
| painting | Who painted the Mona Lisa? | Leonardo da Vinci | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 134 |
| music | Who composed The Four Seasons? | Antonio Vivaldi | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 30685 |
| sport | Which country won the 2018 men's FIFA World Cup? | France | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 68679 |
| mountain | What is the tallest mountain above sea level? | Mount Everest | The tallest mountain above sea level is not mentioned in this passage. [p. 5] | 1 | 2 | 74349 |
| planet | Which planet is closest to the Sun? | Mercury | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 254 |
| novel | Who wrote Pride and Prejudice? | Jane Austen | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 188 |
| zero-capital-japan | Japan capital? | Tokyo | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 113 |
| zero-hokusai | Hokusai nationality? | Japanese | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 91 |
| zero-k2 | K2 elevation? | 8,611 metres | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 131 |
| zero-ada | Ada Lovelace birthplace? | London | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 83 |
| zero-guernica | Guernica painter? | Pablo Picasso | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 152 |
| zero-mozart | Mozart birthplace? | Salzburg | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 134 |
| zero-volcano | Vesuvius country? | Italy | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 165 |
| zero-venus | Venus orbital period? | about 225 Earth days | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 158 |
| zero-sahara | Sahara continent? | Africa | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 154 |
| zero-ice | Antarctica highest mountain? | Mount Vinson | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 134 |
| zero-hockey | NHL championship trophy? | Stanley Cup | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 117 |
| zero-currency | Cambodia currency? | riel | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 100 |
| zero-soprano | Tosca composer? | Giacomo Puccini | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 136 |
| zero-ballet | Giselle composer? | Adolphe Adam | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 119 |
| zero-andorra | Andorra capital? | Andorra la Vella | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 192 |
| zero-machu | Machu Picchu country? | Peru | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 235 |
| zero-printing | Gutenberg birthplace? | Mainz | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 144 |
| zero-architecture | Sagrada Familia architect? | Antoni Gaudí | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 160 |
| zero-language | Esperanto creator? | L. L. Zamenhof | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 129 |
| zero-photos | Daguerreotype inventor? | Louis Daguerre | The retrieved PDF passages do not provide enough evidence to answer. | 0 | 0 | 146 |

Ground truth for mandatory examples: [NASA Moon landing](https://www.nasa.gov/mission/apollo-11/) and [Python 3.14.0 release](https://www.python.org/downloads/release/python-3140/). These references were used for scoring; the app did not provide them.

## Acceptance scenarios

- Document-only: PARTIAL. The BART answer cited page 1 and abstained from provider verification. It omitted the encoder and decoder role names.
- Mixed: FAIL. Neither BART nor Moon evidence was returned.
- Completely out of document: FAIL. The zero-hit cohort produced PDF-only refusals.
- Unrelated Moon question: FAIL with external mode on.
- Recent Python 3.14.0 release: FAIL; the local model became unavailable before any external evidence was displayed.
- External disabled: PASS for the repeated Moon question; insufficient evidence and no citations.
- Service failure: PASS in controlled verifier tests; the browser external fallback is absent.
- Citation integrity: FAIL for the Q&A false-answer case. The genuine URLs and excerpts are unrelated to the requested answer; Analyzer positive control is independently verified.

## Positive control: Analyzer external verification

- RAG stands for Retrieval-augmented generation. — supported. Retrieval-augmented generation (RAG) is a technique that enables large language models (LLMs) to retrieve and incorporate new information from external data sources. [Wikipedia](https://en.wikipedia.org/?curid=75229858)
- RAG stands for Retrieval-augmented generation. — supported. Retrieval-augmented generation (RAG) systems address this challenge by grounding language model responses in relevant documents [Europe PMC](https://europepmc.org/article/MED/43148130)
- RAG stands for Retrieval-augmented generation. — supported. Long and complex documents in knowledge-intensive domains pose significant challenges for retrieval-augmented generation (RAG). [Europe PMC](https://europepmc.org/article/PPR/PPR1389620)
- RAG stands for Retrieval-augmented generation. — supported. Large language models (LLMs) integrated with retrieval-augmented generation (RAG) remain vulnerable to hallucinations when retrieved evidence is incomplete or contradictory. [Europe PMC](https://europepmc.org/article/PPR/PPR1388243)

Direct source HTTP success after clicking the browser links: 1/4 (25.0%). Three Europe PMC browser destinations returned HTTP 403 on this host while Wikipedia opened. The exact excerpts were independently checked against public provider APIs: 4/4 (100.0%). [Link opens](evidence/external-links.jsonl) · [Provider content checks](evidence/external-source-content.json).

## Failure controls

Injected connect failure, timeout and invalid provider response at the external verification boundary; these are controlled tests, distinct from real provider and application browser runs. See [API evidence](evidence/remote-api.json).

[Browser API responses](evidence/browser-questions.jsonl) · [Screenshots](screenshots/) · [Execution log](evidence/browser.log)
