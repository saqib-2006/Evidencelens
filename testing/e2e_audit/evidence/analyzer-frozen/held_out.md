# Analyzer benchmark - held_out

qwen3:4b - 4 papers - 24 real-PDF claims

| Metric | Result |
| --- | ---: |
| Extraction F1 (exact normalized) | 91.7% |
| Source span detection | 100.0% |
| Gold page retrieval recall | 100.0% |
| Gold anchor retrieval recall | 100.0% |
| PDF classification accuracy | 45.8% |
| PDF classification Macro-F1 | 48.9% |
| PDF false refusal rate | 65.0% |
| Citation precision | 50.0% |
| Citation recall | 30.0% |

Controlled conflicts correctly abstained on 2/2 cases and cited both labeled sides in 1 cases.

Live external verification produced 0 results, including 0 with citations. There were 0 total outages and 0 assessment errors. Labeled live probes agreed with expectations at Unavailable over 0/5 usable probes.

PDF labels were written from pinned source passages before the model run. Exact normalized scoring can undercount valid model paraphrases. The JSON retains candidate spans for independent adjudication.

Controlled conflicts use a separately labeled synthetic counterfactual paired with a real source. They are excluded from the main real-PDF metrics. Live provider results depend on run time and coverage.
