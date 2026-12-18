# Independent Analyzer benchmark

The frozen v1 corpus has 60 atomic claims across 10 public arXiv PDFs and four separately reported conflict cases. Six PDFs and 36 real-PDF claims are assigned to development. Four different PDFs and 24 real-PDF claims are held out. Every primary document has three support cases, two contradiction cases (including an attribution or value swap), and one missing-evidence case. Labels and anchors were authored from the source PDFs before running inference. They were checked against the pinned files without a model judge. Independent human review has not been performed.

The PDFs include research articles, multi-column pages, tables, and mathematical text. The corpus covers machine learning papers. It does not measure performance on other domains, scans, or OCR. Documents can have appeared in the model's training data.

## Run locally

Start Ollama with `qwen3:4b` installed, then run these commands from the project directory with its Python environment active.

```powershell
python evaluate_analyzer_real.py --split development --pdf-dir .benchmark-pdfs --check-labels --fetch
python evaluate_analyzer_real.py --split held_out --pdf-dir .benchmark-pdfs --check-labels --fetch
python evaluate_analyzer_real.py --split development --pdf-dir .benchmark-pdfs --output benchmark-results --live-external --resume
python evaluate_analyzer_real.py --split held_out --pdf-dir .benchmark-pdfs --output benchmark-results --live-external --resume
```

The download step fetches the exact public PDF revisions in each manifest and checks their SHA-256 hashes. You can supply existing files in `--pdf-dir`. Results, PDFs, and checkpoints are local artifacts. Use a new output directory for a fresh run. Resume accepts checkpoints with the same manifest, model digest, split, and mode.

## What is scored

- **Extraction** uses case-insensitive normalized exact matching (or an explicit manifest alias), constrained to the corresponding original source span. The report retains unmatched predictions and span candidates for manual adjudication of valid rewordings. Each paper's six claims are presented together, using the normal Analyzer input.
- **Retrieval** uses the independently labeled claim and full PDF text through the production page extraction, chunking, and retrieval logic. It reports gold physical-page and anchor recall separately, even for claims missed during extraction.
- **Classification** reports accuracy, per-class and Macro-F1, confusion counts, and the false refusal rate on claims with decisive PDF evidence. Missing extractions count as end-to-end errors. In all-claims mode, the combined verdict is also scored against the PDF labels so changes from live providers are visible.
- **Citations** require a matching source, physical PDF page, anchor, and support or contradiction relationship. Precision is against labeled anchors. The citation evidence list is intentionally limited, so an equivalent citation on another page can require adjudication.
- **Controlled conflicts** pair an authentic PDF with a generated one-page opposing statement. The supplement is labeled as counterfactual in the manifest. Conflict cases are reported outside the main real-PDF metrics. Entity and benchmark swaps within the public papers remain in the main score.
- **External verification** with `--live-external` runs ten prespecified exact claims through the application's live verification service, independently of extraction. This gives the external track its own fixed inputs and labels. Pass `--external-all` instead to additionally enable inline verification for every predicted claim. Standalone probes allow up to 150 seconds for CPU model assessment. The application's inline verification timeout is used for inline checks. Provider outages, fallback, empty results, and assessment errors are kept visible. External expectations describe expected discoverability and evidence in the configured providers and can change over time.

JSON records the manifest and model hashes, PDF provenance, predictions, retrieved passages, sources, and provider failure details. The Markdown report summarizes the run. Keep held-out labels frozen for comparisons and tune using development only.
