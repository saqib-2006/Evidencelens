"""Smoke-test the deployed UI, proxy, API, and optional SQLite persistence."""

import argparse
import re
import secrets
import subprocess
import time
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parent.parent


def wait_for_api(client, timeout=90):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            response = client.get("/api/", timeout=3)
            if response.is_success and response.json().get("project") == "EvidenceLens":
                return
        except (httpx.HTTPError, ValueError):
            pass
        time.sleep(1)
    raise RuntimeError("EvidenceLens did not become ready through the frontend proxy")


def login(client, credentials):
    response = client.post("/api/login", json=credentials)
    response.raise_for_status()
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="DDCO report 2.pdf")
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--project", help="Recreate the API in this Compose project and verify SQLite persistence")
    args = parser.parse_args()

    with httpx.Client(base_url=args.url, timeout=600, trust_env=False) as client:
        wait_for_api(client)
        html = client.get("/")
        html.raise_for_status()
        assert "<title>EvidenceLens</title>" in html.text
        asset = re.search(r'src="(/assets/[^"]+\.js)"', html.text)
        assert asset, "The UI must be a production build"
        script = client.get(asset[1])
        script.raise_for_status()
        assert "/api" in script.text
        preview_asset = re.search(r"(PdfPage-[A-Za-z0-9_-]+\.js)", script.text)
        assert preview_asset, "Missing lazy-loaded PDF preview"
        preview = client.get(f"/assets/{preview_asset[1]}")
        preview.raise_for_status()
        worker_asset = re.search(r"(/assets/pdf\.worker\.min-[A-Za-z0-9_-]+\.mjs)", preview.text)
        assert worker_asset, "Missing bundled PDF worker"
        worker = client.head(worker_asset[1])
        worker.raise_for_status()
        assert "javascript" in worker.headers.get("content-type", ""), worker.headers


        credentials = {"username": f"smoke-{secrets.token_hex(5)}", "password": secrets.token_urlsafe(24)}
        signup = client.post("/api/signup", json=credentials)
        signup.raise_for_status()
        assert signup.status_code == 201
        headers = login(client, credentials)

        file = {"file": (args.pdf.name, args.pdf.read_bytes(), "application/pdf")}
        assert client.post("/api/upload", files=file).status_code == 401
        uploaded = client.post("/api/upload", files=file, headers=headers)
        uploaded.raise_for_status()
        payload = uploaded.json()
        assert payload["pages"] == 6
        assert payload["total_chunks"] == len(payload["chunks"]) == len(payload["chunk_pages"])
        payload["question"] = "What does BCD stand for in the report?"

        result = client.post("/api/answer", json=payload, headers=headers)
        result.raise_for_status()
        answer = result.json()
        assert answer["status"] == "answered", answer
        assert "binary coded decimal" in answer["answer"].casefold(), answer
        assert any(
            citation["page"] == 5 and citation["quote"] in payload["chunks"][citation["chunk_index"]]
            for citation in answer["citations"]
        ), answer
        print("Production frontend, API proxy, signup, login, protected PDF upload, and Ollama page 5 citation passed.")

        if args.project:
            subprocess.run(
                ["docker", "compose", "-p", args.project, "up", "-d", "--force-recreate", "--no-deps", "api"],
                cwd=ROOT, check=True,
            )
            wait_for_api(client)
            # A token issued before replacement must still authorize a document request.
            retrieval = client.post("/api/retrieve", json=payload, headers=headers)
            retrieval.raise_for_status()
            assert retrieval.json()
            login(client, credentials)
            print("API replacement preserved the account and its original session token.")


if __name__ == "__main__":
    main()
