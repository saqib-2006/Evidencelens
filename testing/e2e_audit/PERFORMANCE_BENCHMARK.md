# Performance benchmark

- Browser Q&A: n=34, min 0.083s, median 0.159s, mean 25.086s, p95 121.808s, max 158.473s
- Zero-hit browser cohort: n=20, min 0.083s, median 0.135s, mean 0.140s, p95 0.192s, max 0.235s
- Other browser Q&A: n=14, min 0.134s, median 62.121s, mean 60.723s, p95 158.473s, max 158.473s
- Ingestion tests including rejections: n=8, min 0.004s, median 0.005s, mean 0.006s, p95 0.014s, max 0.014s
- Independent retrieval: n=5, min 0.004s, median 0.005s, mean 0.005s, p95 0.006s, max 0.006s
- Analyzer live batches: n=4, min 79.710s, median 110.204s, mean 116.072s, p95 164.170s, max 164.170s
- Frozen median PDF batch: 150617.5 ms.

Browser, Analyzer, and frozen jobs shared the local model during part of this run. Nearest-rank p95 is descriptive for small samples. Stage-level inference, cold loading, utilization over time and leak testing remain unmeasured. [Hardware and models](evidence/environment.json).
