# Analyzer results

First two batches score unique historical cases by exact claim match, label and the gold page/anchor for decisive claims. Repeat batches are separate.

- Trial 0 direction: contradicted → contradicted; citation match True.
- Trial 0 modal: supported → supported; citation match True.
- Trial 0 certainty: insufficient_evidence → insufficient_evidence; citation match None.
- Trial 0 quantity: insufficient_evidence → insufficient_evidence; citation match None.
- Trial 1 proposal: supported → missing; citation match False.
- Trial 1 wrong-date: contradicted → missing; citation match False.
- Trial 1 name: supported → missing; citation match False.
- Trial 1 missing: insufficient_evidence → missing; citation match None.
- Trial 1 opinion: excluded → missing; citation match None.
- Trial 2 direction: contradicted → contradicted; citation match True.
- Trial 2 modal: supported → supported; citation match True.
- Trial 2 certainty: insufficient_evidence → insufficient_evidence; citation match None.
- Trial 3 direction: contradicted → contradicted; citation match True.
- Trial 3 modal: supported → supported; citation match True.
- Trial 3 certainty: insufficient_evidence → insufficient_evidence; citation match None.

Repeated identical input: 3/3 (100.0%) matching verdicts and 3/3 (100.0%) matching full citation lists. Timeouts count as incomplete end-to-end cases, separately visible in the HTTP evidence.

Frozen run: 24 scored claims, 6 checkpoint batches. See [frozen output](evidence/analyzer-frozen/) and [machine-readable details](test_results.json). Confidence scores are unavailable.
