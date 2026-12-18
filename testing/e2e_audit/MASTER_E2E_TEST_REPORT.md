# EvidenceLens end-to-end audit

Branch `main`, base commit `30b48b24655948967834d6d10929d15183c92b5b`. Audited the working tree, including its existing uncommitted implementation. Application source was not edited. Runs used a separate SQLite database and local Qwen3:4B.

**Readiness: PARTIAL for academic demonstrations and local use. FAIL for public beta and production.**

- Existing regression suite: 75 passed. Frontend type check and production build passed.
- API and controlled provider checks: 34/35 (97.1%).
- External-only Q&A: 0/31 (0.0%) correctly externally grounded. The external toggle only verifies a PDF-grounded answer after drafting.
- Frozen Analyzer: 11/24 (45.8%) verdict accuracy. Citation recall: 0.3. 6 frozen batches recorded.
- Known retrieval failure: the deliberately misspelled voltage query ranked the wrong page first.
- Browser Q&A timing: n=34, min 0.083s, median 0.159s, mean 25.086s, p95 121.808s, max 158.473s.

- Isolated missing-model checks: 2 logged responses. PDF viewer smoke check: {"citation_page": 1, "highlight": true, "magnifier": true, "zoom": true, "pdf_after_refresh": true}. Untrusted document probe passed: True. Browser UI checks: {"keyboard_module": true, "empty_analyzer_disabled": true, "mobile_no_overflow": true, "theme_keyboard": true, "refresh_preserves_module": true, "sign_out_sign_in": true, "analyzer_logout_visible": false}.

## Coverage limits

This audit records actual samples, including the completed 24-claim frozen run. It does not meet the requested breadth of 100 diverse claims, 50 Q&A cases, 30 adversarial cases, and 10 full journeys. The mandatory twenty-case external cohort completed. Additional browser questions were stopped after the mandatory cases and frozen run because model-bound requests ran up to two minutes and timed out under overlapping load. Exhaustive accessibility, image-only scans, large-file stress, full dependency coverage, and Docker startup remain unverified. Browser app evidence and controlled provider failures are reported separately.

## Reports

- [Test plan](TEST_PLAN.md) · [Coverage matrix](FEATURE_COVERAGE_MATRIX.md)
- [AI evaluation](AI_EVALUATION_RESULTS.md) · [Analyzer](HALLUCINATION_ANALYZER_RESULTS.md) · [RAG](RAG_EVALUATION_RESULTS.md)
- [Mandatory external acceptance](EXTERNAL_RETRIEVAL_AND_CITATION_RESULTS.md) · [Performance](PERFORMANCE_BENCHMARK.md)
- [Security](SECURITY_AUDIT.md) · [Bug register](BUG_AND_FAILURE_REGISTER.md) · [Root causes](ROOT_CAUSE_ANALYSIS.md)
- [Deployment](DEPLOYMENT_READINESS.md) · [Improvement plan](PRIORITIZED_IMPROVEMENT_PLAN.md)
- [Dataset](evaluation_dataset.jsonl) · [Raw test results](test_results.json) · [Chart-ready metrics](metrics.csv)

