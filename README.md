# EvidenceLens

EvidenceLens is a local-first evidence-grounded PDF question-answering app. Upload a PDF, ask a question, and receive an answer with page citations linked to the source text. A React frontend presents the document and evidence, while FastAPI and a local Ollama model handle retrieval and answer generation.

## Features

- PDF upload and text extraction with original page numbers
- Grounded, citation-backed answers
- Page-level PDF evidence view with text highlighting
- Account signup and login with bearer-token sessions
- Optional external verification of individual claims
- Local Ollama inference for ordinary document questions
- Docker Compose deployment with persistent account and model storage

## Architecture

- `frontend/`: React 19, Vite, Tailwind CSS, and PDF.js
- `main.py`: FastAPI application, PDF processing, retrieval, and answer orchestration
- `auth.py`: signup, login, bearer-token sessions, and SQLite accounts
- `verification.py`: optional public-source claim verification
- `ollama_settings.py`: Ollama endpoint and model configuration
- `compose.yaml`: Ollama, model initialization, FastAPI, and nginx services

The default Compose deployment exposes only the web app on `127.0.0.1:8080`. PDF documents and conversations remain in the browser tab; account sessions are stored in a SQLite volume.

## Quick start with Docker

Requirements:

- Docker Engine
- Docker Compose v2

From the project root:

```bash
docker compose up -d --build --wait --wait-timeout 1800
docker compose ps
```

Open <http://127.0.0.1:8080>, create an account, upload a text PDF, and ask a question.

The first start downloads the default `qwen3:4b` Ollama model. After it is available, subsequent starts use the cached model. Stop the stack with:

```bash
docker compose down
```

This preserves accounts and downloaded models in Docker volumes. Use `docker compose down --volumes` only if you want to delete both volumes.

For the full deployment and configuration guide, see [DEPLOYMENT.md](DEPLOYMENT.md).

## Local development

### Backend

Create a Python environment and install the backend dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Start Ollama and download the default model:

```bash
ollama pull qwen3:4b
```

Start FastAPI:

```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### Frontend

Use Node.js 22.12 or newer:

```bash
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173> and create an account.

See [frontend/README.md](frontend/README.md) for frontend-specific details.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `EVIDENCELENS_PORT` | `8080` | Loopback port published by Docker Compose |
| `EVIDENCELENS_OLLAMA_MODEL` / `OLLAMA_MODEL` | `qwen3:4b` | Ollama model used by the API and model initializer |
| `EVIDENCELENS_OLLAMA_URL` | `http://ollama:11434` | Ollama API URL inside Compose |
| `EVIDENCELENS_AUTH_DB` | `/var/lib/evidencelens/accounts.sqlite3` | SQLite account database path |
| `OLLAMA_IMAGE` | `ollama/ollama:0.40.19` | Ollama container image |

The frontend is configured to call `/api` through nginx in the Compose deployment.

## Testing

The Python suite uses pytest:

```bash
pytest
```

The suite covers protected routes, signup and login, PDF extraction, grounded citations, quantity and scope checks, and external-verification behavior.

Build the frontend bundle with:

```bash
cd frontend
npm ci
npm run build
```
