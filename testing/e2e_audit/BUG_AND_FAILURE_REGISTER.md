# Bug and failure register

| ID | Severity | Finding | Reproduction and target regression |
|---|---|---|---|
| EL-001 | High | External answering is unreachable without a valid PDF answer | Upload BART and ask the Moon question with external checks enabled. Require a correct answer and at least one opened, relevant non-PDF citation. |
| EL-002 | High | A mixed question loses available PDF evidence | Ask the compound BART/Moon question. Require separately sourced subanswers with PDF and external citation provenance. |
| EL-003 | Medium | Misspelled retrieval ranks the wrong page first | Ask the silver sensor voltage query with “vollts” and “silvr”. Require page 2 first. |
| EL-004 | Low | Sign-out absent inside Analyzer | On mobile, switch to Document Intelligence and open Documents to sign out. Add a global account control. |
| EL-007 | High | Refusal presented as a verified answer and sent to external verification | Ask for the tallest mountain with BART selected. An unrelated PDF quote is cited and Denali and Nanga Parbat appear as contradictions. Require refusal or a correctly grounded Everest answer with no unrelated PDF citations. |
| EL-006 | Medium | Europe PMC citation destination denied access in this environment | Three genuine article URLs returned HTTP 403 while the provider API supplied the cited abstracts. Show provenance and handle inaccessible link targets explicitly. |
| EL-005 | Medium | Upload handler lacks a size guard (static finding) | Confirm bounded upload and return an actionable rejection above the configured limit using safe fixture sizes. |

[Raw browser responses](evidence/browser-questions.jsonl) · [API evidence](evidence/remote-api.json).
