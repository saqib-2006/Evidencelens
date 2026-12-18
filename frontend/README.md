# EvidenceLens frontend

The React and Vite frontend runs locally. FastAPI handles accounts, PDF extraction, grounded questions, and optional external verification. Ollama supplies the local model. The PDF viewer, fonts, and icons are bundled with the app.

## Run locally

Use Node.js 22.12 or newer and the existing EvidenceLens Python environment.

1. Start Ollama. If needed, run `ollama pull qwen3:4b` once to download the local model.
2. Start FastAPI from the EvidenceLens project folder:

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
   ```

3. In a second terminal, run the frontend:

   ```powershell
   cd frontend
   npm ci
   npm run dev
   ```

4. Open [EvidenceLens on localhost](http://localhost:5173). Use Create an account on your first visit.

## How the workspace works

- Signup and login use `POST /signup` and `POST /login`. Upload and grounded answers use `POST /upload` and `POST /answer` with the login token.
- Documents and question history live in the current tab. Reloading clears them. The session token lives in session storage until sign-out or expiry.
- Citation buttons open the original PDF page. The evidence drawer highlights the exact extracted quote, with an on-page highlight when the PDF text layer can be aligned.
- External verification is optional. Turning it on allows the backend to send individual claims to its public evidence providers. Ordinary PDF questions stay local.
- Run `npm run build` to produce a bundled build in `dist/`.

## Editorial workspace

The main workspace keeps a 280 px document pane and a 420 px evidence pane. Below 1024 px, both open as keyboard-dismissable drawers. Theme and pointer settings are saved in this browser. The precise pointer is unavailable on touch devices and when reduced motion is enabled. Text entry, answer selection, evidence selection and the PDF viewer use the native pointer.

The cited workspace uses the existing bearer-authenticated answer endpoint and document routes. Its responses omit a grounding confidence score, a token stream and live verification-stage events. The interface displays completed answers, real request activity and the distinct cited-chunk count. Evidence text uses the exact quote when it is present in the original chunk and explains an unmatched quote when necessary.

```powershell
npm ci
npm run typecheck
npm run build
```
