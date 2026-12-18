# Feature coverage matrix

| Feature or risk | Status | Evidence |
|---|---|---|
| Startup and frontend/backend connection | PASS | Production Vite preview, isolated live FastAPI, local Ollama |
| Signup, login, sign-out and auth validation | PASS | Browser and API; wrong credentials and duplicate signup checked |
| Auth-protected requests and PDF account isolation | PASS | Five protected endpoints returned 401 and cross-account original PDF returned 404 |
| Keyboard switching, theme, empty state, mobile width and refresh | PASS on sampled interactions | Chromium, 390 px viewport |
| Sign-out available from Analyzer | FAIL | Switch to Document Intelligence and open the Documents drawer to sign out |
| PDF upload, multiple uploads, invalid/blank/encrypted files | PASS on sampled inputs | BART and small fixtures; duplicate uploads persist independently |
| Scanned PDFs and uploads without extractable text | NOT IMPLEMENTED for OCR | Blank page correctly rejected; image-based scan fixture untested |
| Deletion and vector search | NOT IMPLEMENTED | No deletion API or embedding retrieval path |
| Large upload and concurrent processing limits | NOT TESTED | Unbounded whole-file read observed statically |
| Retrieval | PARTIAL | Exact, paraphrase, comparison and absent cases passed; typo failed |
| Document grounded Q&A and page viewer | PARTIAL | Browser BART question returned physical page 1 evidence; exact role names omitted |
| Analyzer core verdicts, chart and evidence | PARTIAL | Historical cases, frozen batch scores, external positive control and mixed inputs |
| External verification of claim evidence | PARTIAL | Live source excerpts; direct article access can fail even when provider API returns evidence |
| External-only and mixed answering | FAIL | Browser refusal or timeout; no external fallback |
| Invalid provider and model service failures | PASS on controlled cases | Transparent abstention or HTTP 503; real outage and overload recovery not fully characterized |
| Authentication and dependency security | PARTIAL | CORS and account isolation passed; frontend audit snapshot, no Python advisory scan |
| Docker clean boot/persistence | BLOCKED | No Docker CLI or runtime detected |
| Firefox, Safari, deep accessibility, performance saturation and long-term reliability | NOT TESTED | Chromium sample only; no destructive load testing |
