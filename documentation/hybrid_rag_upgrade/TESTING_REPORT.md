# TESTING REPORT

Baseline: 84 regressions. Added tests for authoritative saved-document scope, cross-user rejection, RRF and repeatable Qdrant upserts via mock transport. The benchmark script and raw results allow ranking checks to be reproduced on the existing PDFs. Docker was unavailable.

Final run: 87 tests passed (one existing test-client deprecation warning). TypeScript checking and Vite production build passed. Qdrant interactions in regression tests used HTTP MockTransport. The CPU comparison exercised exact cosine with ONNX, not a live Qdrant service.
