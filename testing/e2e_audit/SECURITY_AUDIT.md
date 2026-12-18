# Security and privacy audit

Local, non-destructive checks covered authentication, CORS, validation and a separate account requesting a protected PDF. No credentials or bearer tokens are retained in the report.

- wrong-password: HTTP 401.
- wrong-password: HTTP 401.
- no-session-ask: HTTP 401.
- no-session-answer: HTTP 401.
- no-session-upload: HTTP 401.
- no-session-retrieve: HTTP 401.
- no-session-analyze: HTTP 401.
- cross-account-pdf: HTTP 404.
- cors-http://localhost:5173: HTTP 200.
- cors-https://untrusted.example: HTTP 400.

The browser sends claims to the local API. When external checks are enabled, the API can send claim terms to configured public providers. Dependency scan results are recorded in evidence when available. This is a partial assessment; XSS/injection, extended adversarial content, session revocation, load and database failures were not comprehensively verified. The upload handler reads the entire file into memory without an application-level size check. npm production audit reported zero known advisories in the returned snapshot; pip-audit was unavailable.
