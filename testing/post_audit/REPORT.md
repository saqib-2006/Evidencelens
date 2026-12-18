# Post-audit release gate

This implementation follows the immutable end-to-end audit in [testing/e2e_audit](../e2e_audit/MASTER_E2E_TEST_REPORT.md). No public deployment was performed. Evidence and measurement files are under [results](results/).

## Root causes and changes

- The checkout contained outdated versions of the API and route tests. The audited application was recovered from the saved source snapshot and the authenticated legacy endpoint was restored before making changes.
- The Q&A route treated a failed PDF check as terminal. It now separates independently worded subquestions, keeps supported PDF claims, and searches public providers only for unanswered portions when allowed. An external result names the specific provider excerpt; it never carries a PDF page citation. An all-provider outage is distinct from no supporting sources or failure to assess the returned evidence.
- A generated refusal phrased as “not mentioned in this passage” passed the old filter. The new filter applies during PDF draft validation and to final PDF and external candidates. External answering uses provider-ranked sentence windows, index selection, source-exact quotes and a separate model review against the question and quote. Provider dates appear when available. For Europe PMC records, PubMed or DOI identifiers from the provider metadata produce alternative links; link accessibility still depends on the destination.
- Lexical matching failed on two typos. Unique one-edit candidates can contribute discounted evidence only when the chunk already shares an exact query term. This deliberately leaves zero-overlap searches empty.
- The audited Analyzer located all labeled decisive anchors but often failed to turn them into validated citations. Exact excerpt selection is retried when a draft proposes only rejected quotes, and omitted sentences get a targeted extraction retry. Physical-unit checks prevent an unrelated table count from contradicting a charge measurement, and percentage changes stay distinct from percentage-point changes.
- PDF uploads are capped at 25 MiB before reading the file into application memory. This does not replace an ingress-level request limit.

## Measurement scope

The external score requires an answered result, a matching answer key in both the answer and a supported external excerpt, and no irrelevant PDF citation. Proper-name and numerical aliases are declared in the scorer. Exact-key matching can undercount valid paraphrases and does not independently certify every factual assertion. A mixed answer is checked separately because the two parts have different provenance.

The development ablation uses the same gold claims and retrieved passages for each paired trial. It compares free-form quote generation to exact index selection while retaining validation. It is distinct from the frozen full-pipeline run. The new Analyzer sample uses separately authored synthetic reference passages, not a new real-PDF corpus or independent human annotation.

The load check is bounded to eight authenticated document-list reads and one over-limit upload. It is not an inference saturation test. Existing account-isolation and provider-failure controls were rerun. Docker remains unavailable in the current Windows environment. Public release is blocked pending evaluation and outstanding security, sustained-load and container checks.

## Final measurements

| Metric | Original audit | Post-audit run | Release target |
|---|---:|---:|---:|
| External Q&A, strict answer-and-excerpt key | 0/31 | 15/31 (48.4%) | 90% |
| Frozen Analyzer accuracy | 11/24 (45.8%) | 12/24 (50.0%) | 85% |
| Frozen Analyzer Macro-F1 | 48.9% | 50.5% | 80% |
| Frozen Analyzer citation precision | 50.0% | 34.3% | 90% |
| Frozen Analyzer citation recall | 30.0% | 40.0% | 80% |
| Frozen Analyzer contradiction recall | 3/8 (37.5%) | 6/8 (75.0%) | 85% |
| Frozen Analyzer false refusal rate | 65.0% | 45.0% | Below 15% |

All 31 original external questions were rerun with the live providers and local model. The strict scorer requires the answer key in the answer and exact cited excerpt. Manual inspection accepts one additional case: the article title names L. L. Zamenhof and the excerpt identifies Zamenhof as the creator of Esperanto. This gives 16/31 with that source-title adjudication. Thirteen cases abstained. Two reached an incorrect answer despite exact quotes and the second model review. The Mozart response named a museum rather than Salzburg; the Giselle response confused the ballet with a composer named Giselle. These are source-selection or relevance-review failures and remain release blockers. The Moon and Everest cases now returned correct externally sourced answers; the Python release-date case still abstained.

The six-case development diagnostic scored 4/6 using model-written quotes and 5/6 using indexed excerpts with the existing guards. Both incorrectly contradicted the missing battery-drain claim before the unit fix. The recovered Transformer contradiction used authentic alternate wording but missed the labeled anchor. In the final frozen run, precision fell while recall increased. Three claims without a contradiction label were marked contradicted, including two labeled insufficient evidence. The two controlled conflict cases still abstained and now cited both labeled sides. Exact retrieval recall for the labeled anchors remained 100%, so the prominent real-PDF limitation remains extracting and validating decisive, correctly scoped evidence.

The nine new synthetic Analyzer cases scored 8/9, with 93.3% Macro-F1 and 6/6 correct emitted citations. That small sample is separate from the frozen real-PDF benchmark and does not meet the release gate on its behalf. Browser validation confirmed the mixed BART/Moon answer, original PDF page citation and a separate supported external source. The browser run kept the wording “Bidirectional and Auto-Regressive Transformers” from the PDF; it did not explicitly name their encoder and decoder roles.

The final suite passed all 84 tests and all 35 original controlled checks. Vite build and TypeScript check passed. The 8 authenticated reads returned HTTP 200 and the over-limit PDF returned HTTP 413. Frontend production dependency and Python local-environment advisory scans reported no known vulnerabilities at scan time. This is a snapshot, not a security certification. The Europe PMC follow-up verified one replacement link opened (HTTP 200), while two other replacement destinations returned HTTP 403 in this environment. Original audit SHA-256 comparison covered 74 files with no differences.

**Release status: blocked.** The hard targets were missed, citation precision regressed, and live inference saturation, extended application security and clean Docker deployment remain unverified.

The independent external question set returned 3/4 strictly grounded answers. The literature case stopped at “Ursula K.” because the candidate sentence ended at an abbreviation. The external-Q&A refusal rate on the original answerable questions fell from 29/31 to 13/31. The final run's median on those questions was 9.33 seconds; the new path performs real provider and model work, so the audit's fast zero-hit refusals are not a performance baseline for that work. The frozen Analyzer median was 120.77 seconds per PDF batch versus 150.62 seconds in the audit, with overlapping model work in both runs.

**Reproduce and inspect:** [External answer records](results/external-live.jsonl), [scored external cases](results/external-scored.json), [frozen Analyzer](results/frozen-analyzer.md), [development ablation](results/analyzer-dev-ablation.jsonl), [independent Analyzer](results/unseen-analyzer-live.json), and [mixed browser screenshot](results/browser-mixed-final.png). Public provider interfaces were checked against [MediaWiki Search](https://www.mediawiki.org/wiki/API%3ASearch/en) and [Europe PMC REST search](https://dev.europepmc.org/RestfulWebService).
