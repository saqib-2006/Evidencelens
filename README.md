# EvidenceLens

EvidenceLens is a local FastAPI and React workspace for document Q&A and checking AI-generated claims. Both modules use the configured local Ollama model. Optional external verification queries public sources.

## Run locally

1. Start Ollama and make sure `qwen3:4b` is available with `ollama pull qwen3:4b`.
2. Install the Python dependencies with `python -m pip install -r requirements.txt`.
3. Start the API with `python -m uvicorn main:app --host 127.0.0.1 --port 8000`.
4. In another terminal, run `npm ci` and `npm run dev` from `frontend/`. Open [the local app](http://localhost:5173) and sign in.

For the CPU-only Windows setup tested here, start Ollama with CUDA and Vulkan devices disabled. Set these variables in the terminal that starts the server.

```powershell
$env:CUDA_VISIBLE_DEVICES = '-1'
$env:GGML_VK_VISIBLE_DEVICES = '-1'
ollama serve
```

For an existing Docker Compose installation, rebuild the frontend and API with `docker compose up --build -d`. Open [the Compose app](http://localhost:8080). The existing SQLite volume retains accounts and saved PDFs. See [DEPLOYMENT.md](DEPLOYMENT.md).

## Analyze AI-generated text

Upload reference PDFs in **Document Intelligence**. PDFs uploaded after persistence was introduced are saved to your account and reload when you sign back in. Then switch to **Hallucination Analyzer**. Paste up to 6,000 characters, select up to eight references, and run **Analyze content**. You can leave documents unselected to analyze without local evidence. The external toggle is optional and sends extracted claims to the public evidence providers.

Open a claim in the report to see its reason, exact PDF quotes and pages, and external links when available. Green means supported, red means contradicted, and amber means insufficient evidence. Purple identifies an overlapping span with different claim verdicts. A compound sentence can have several independently scored claims. Opinions are reported separately.

The rates use the extracted factual claims as their denominator. The contradicted rate measures conflicts with the evidence consulted. It does not establish real-world accuracy. Empty factual sets have zero percentages.

### API

`POST /analyze` requires the same bearer token as document Q&A. `POST /upload` stores the file and its page-indexed chunks under the signed-in account. `GET /documents` restores that account's saved references. `GET /documents/{id}/pdf` loads the original for the citation preview. The browser passes the selected references to `POST /analyze`.

```json
{
  "content": "The bridge opened in 2021.",
  "documents": [{
    "name": "bridge.pdf",
    "chunks": ["The bridge opened in 2021."],
    "chunk_pages": [4]
  }],
  "verify_external": false
}
```

The response includes original content, extracted claims with Unicode character offsets, separate document and external evidence, per-claim verdicts and explanations, excluded text spans, counts and percentages, external verification status, and processing milliseconds. Browse the schema at [FastAPI docs](http://127.0.0.1:8000/docs). The analyzer uses Ollama for extraction and contextual assessment, existing retrieval per claim, and deterministic quote and number checks. The default installation does not require a second inference runtime.

## Test and evaluate

- `python -m pytest -q` runs the regression suite with pytest installed in the development environment.
- `python evaluate_analyzer.py` runs the labeled fixtures through a controlled model stub.
- `python evaluate_analyzer.py --live` runs the same data against local Ollama. Repeat `--case` to select cases, or pass `--dataset analyzer_holdout.json` for the separately labeled set. Live extraction matches normalized answer text, so otherwise valid paraphrases can score as misses.
- `npm run build` from `frontend/` builds the two-module app.

## Independent Analyzer benchmark

The benchmark uses pinned public PDFs, a document-level held-out split, and live
external verification. The [benchmark guide](analyzer_benchmark/README.md) describes
the gold labels, scoring, and commands for a local run.

## Experimental hybrid retrieval

The default remains lexical. An authenticated saved-document request can opt into the
server's Qdrant-backed vector mode or RRF mode by enabling the configuration described
in [the hybrid upgrade guide](documentation/hybrid_rag_upgrade/SETUP_AND_DEPLOYMENT_GUIDE.md).
SQLite remains authoritative for ownership and citation text. See the
[frozen retrieval comparison](documentation/hybrid_rag_upgrade/COMPARATIVE_EVALUATION.md)
for the measured ranking regression that keeps hybrid disabled by default.
