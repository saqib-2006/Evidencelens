import json, os, sys, tempfile, time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path.cwd()))
from fastapi.testclient import TestClient
from pypdf import PdfReader
from main import app, clean_text, chunk_text

root = Path(sys.argv[1])
pdf = Path(sys.argv[2])
fixtures = Path("testing/e2e_audit/evidence")
rows = [json.loads(line) for name in ("browser-questions.jsonl", "zero-hit-browser.jsonl")
        for line in (fixtures / name).read_text(encoding="utf-8").splitlines()]
chunks, pages = [], []
for number, page in enumerate(PdfReader(pdf).pages, start=1):
    extracted = chunk_text(clean_text(page.extract_text() or ""))
    chunks.extend(extracted)
    pages.extend([number] * len(extracted))
with tempfile.TemporaryDirectory(dir=root) as directory, patch("auth.DATABASE", Path(directory)/"eval.sqlite3"), TestClient(app) as client:
    account = {"username":"post-audit-test","password":os.urandom(16).hex()}
    assert client.post("/signup", json=account).status_code == 201
    token = client.post("/login",json=account).json()["access_token"]
    headers = {"Authorization":"Bearer "+token}
    dataset = Path("testing/post_audit/unseen-questions.jsonl")
    unseen = [json.loads(line) for line in dataset.read_text(encoding="utf-8").splitlines()]
    already = {json.loads(line)["id"] for line in (root/"external-live.jsonl").read_text().splitlines()}
    for case in [*rows, *unseen]:
        if case["id"] in already: continue
        start = time.perf_counter()
        response = client.post("/answer", headers=headers, json={
            "question":case["question"],"chunks":chunks,"chunk_pages":pages,"verify_external":case["external"]})
        result = dict(id=case["id"],question=case["question"],expected=case["expected"],external=case["external"],
                      ms=round((time.perf_counter()-start)*1000),http=response.status_code,result=response.json())
        with (root/"external-live.jsonl").open("a",encoding="utf-8") as output:
            output.write(json.dumps(result)+"\n")
        print(case["id"],response.status_code,result["result"].get("status"),result["ms"],flush=True)

