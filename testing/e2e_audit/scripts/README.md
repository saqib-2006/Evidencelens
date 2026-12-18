# Executing the audit again

From the EvidenceLens checkout with Ollama serving qwen3:4b, create a new audit output directory and provision the repository's Python and frontend dependencies plus Playwright Chromium in your audit environment. The scripts in this folder reflect this Windows host. Adjust their output root and fixture paths for another checkout.

Build the React frontend with VITE_API_URL=/api into the audit-only web-build directory. Run the preview with EVIDENCELENS_DEV_API=http://127.0.0.1:18031 and use EVIDENCELENS_AUTH_DB pointing at an isolated SQLite file outside version control. The browser harness starts isolated Preview and FastAPI processes on ports 15181 and 18031. The API, stress, UI and source-link probes target those services while they are running. SQLite files and dependencies are excluded from the deliverables.

The frozen Analyzer command uses evaluate_analyzer_real.py --split held_out --pdf-dir <revision-pinned-pdfs> --output <audit-evidence/analyzer-frozen> --jobs 1. Run timed workloads serially for hardware-comparable latency. Run scripts/report.py after collecting results. The zero-hit cohort uses the preselected, locally verified fixture questions in evidence/zero-hit-selected.json.
