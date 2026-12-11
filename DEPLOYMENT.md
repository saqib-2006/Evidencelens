# EvidenceLens local deployment

The Compose stack serves the bundled React app at [EvidenceLens](http://127.0.0.1:8080). Nginx routes same-origin API requests to FastAPI and serves the PDF.js worker and bundled fonts. Ollama and FastAPI are on the internal network. Only the web port is published, and it is bound to the loopback interface.

## Start

With a running Docker engine and Docker Compose v2, run this from the project directory:

```powershell
docker compose up -d --build --wait --wait-timeout 1800
docker compose ps -a
```

The first start pulls container images, installs build dependencies, and downloads the default Ollama model, `qwen3:4b`. The API starts after the model is available. Subsequent starts reuse the existing model. No API keys or subscription are required by EvidenceLens.

To follow the first download:

```powershell
docker compose logs -f model-init ollama
```

Open [EvidenceLens](http://127.0.0.1:8080), create an account, upload a text PDF, and ask a question. Cite a page to open the evidence canvas. External verification is optional and uses public internet sources. Local PDF answering can run offline once the images and model are present.

## Storage and configuration

- `sqlite-data` stores accounts and sessions, including across API container replacement.
- `ollama-models` stores the Ollama model cache.
- `docker compose down` stops the stack and preserves both volumes. The `--volumes` flag deletes those volumes, including accounts and models.
- Uploaded PDFs and conversations live in the browser tab. Reloading clears them.
- `EVIDENCELENS_PORT` changes the loopback port. `OLLAMA_MODEL` changes the model pulled and used by the API. Choose an Ollama model that supports structured output. `OLLAMA_IMAGE` can pin the shared Ollama container image to a tag or digest.

## Test with fresh containers and volumes

Use a new Compose project name to isolate its accounts and models. The following smoke test uses the existing Python environment and your six-page DDCO sample. Its final step recreates the API container and verifies both account login and the previously issued token.

```powershell
$env:EVIDENCELENS_PORT = '8081'
docker compose -p evidencelens-clean up -d --build --wait --wait-timeout 1800
.\.venv\Scripts\python.exe scripts/smoke_deployment.py "$env:USERPROFILE\Downloads\DDCO report 2.pdf" --url http://127.0.0.1:8081 --project evidencelens-clean
docker compose -p evidencelens-clean down
Remove-Item Env:EVIDENCELENS_PORT
```
