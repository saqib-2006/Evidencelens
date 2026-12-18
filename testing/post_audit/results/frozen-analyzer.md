# Analyzer benchmark - held_out

qwen3:4b - 4 papers - 24 real-PDF claims

| Metric | Result |
| --- | ---: |
| Extraction F1 (exact normalized) | 91.7% |
| Source span detection | 100.0% |
| Gold page retrieval recall | 100.0% |
| Gold anchor retrieval recall | 100.0% |
| PDF classification accuracy | 50.0% |
| PDF classification Macro-F1 | 50.5% |
| PDF false refusal rate | 45.0% |
| Citation precision | 34.3% |
| Citation recall | 40.0% |

Controlled conflicts correctly abstained on 2/2 cases and cited both labeled sides in 2 cases.

Live external verification produced 0 results, including 0 with citations. There were 0 total outages and 0 assessment errors. Labeled live probes agreed with expectations at Unavailable over 0/5 usable probes.

PDF labels were written from pinned source passages before the model run. Exact normalized scoring can undercount valid model paraphrases. The JSON retains candidate spans for independent adjudication.

Controlled conflicts use a separately labeled synthetic counterfactual paired with a real source. They are excluded from the main real-PDF metrics. Live provider results depend on run time and coverage.
