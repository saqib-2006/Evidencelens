# AI evaluation results

- API checks: 34/35 (97.1%).
- Out-of-document external retrieval trigger: 1/31 (3.2%).
- Zero-hit Q&A external retrieval trigger: 0/20 (0.0%).
- Out-of-document external citations returned: 2.
- Out-of-document false refusals: 29/31 (93.5%).
- Out-of-document correctly externally grounded: 0/31 (0.0%).
- Q&A external citation relevance to the requested answer: 0/2 (0.0%).
- Q&A provider API excerpt match: 2/2 (100.0%).
- Analyzer provider API excerpt match: 4/4 (100.0%).
- Analyzer external link HTTP success: 1/4 (25.0%).
- RAG historical stress end-to-end verdicts including exclusion: 4/9 (44.4%).
- RAG historical stress gold citation anchors: 2/5 (40.0%).
- Repeated identical Analyzer verdicts: 3/3 (100.0%).
- Repeated identical Analyzer citation lists: 3/3 (100.0%).
- Frozen verdict accuracy: 11/24 (45.8%).

Frozen per-class and confusion results: `{"correct": 11, "accuracy": 0.4583333333333333, "macro_f1": 0.4888357256778309, "matched_only_accuracy": 0.5, "false_refusal_rate": 0.65, "per_class_f1": {"supported": 0.5, "contradicted": 0.5454545454545454, "insufficient_evidence": 0.42105263157894735}, "confusion": {"supported": {"supported": 4, "contradicted": 0, "insufficient_evidence": 6, "missing": 2}, "contradicted": {"supported": 0, "contradicted": 3, "insufficient_evidence": 5, "missing": 0}, "insufficient_evidence": {"supported": 0, "contradicted": 0, "insufficient_evidence": 4, "missing": 0}}}`. Atomic matches and span detection are independent of verdict scoring. [Metrics CSV](metrics.csv).
