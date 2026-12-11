import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from evaluation_fixtures import DATA, EXTERNAL_CASES, make_pdf, model_response, mock_answer
from main import app
from verification import ExternalSource, verify_claim


def account(client):
    credentials = {"username":"evaluation", "password":"test-password-for-local-evaluation"}
    signup = client.post("/signup", json=credentials)
    signup.raise_for_status()
    login = client.post("/login", json=credentials)
    login.raise_for_status()
    return {"Authorization": "Bearer " + login.json()["access_token"]}


def evaluate_documents(live):
    scores = {"retrieval_top1": {}, "citation_page_and_passage": {}, "answer_outcome": {}}
    with TemporaryDirectory() as scratch, patch("auth.DATABASE", Path(scratch) / "evaluation.sqlite3"):
        with TestClient(app) as client:
            headers = account(client)
            for document in DATA:
                response = client.post("/upload", headers=headers, files={
                    "file": (document["id"] + ".pdf", make_pdf(document["pages"]), "application/pdf"),
                })
                response.raise_for_status()
                uploaded = response.json()
                for case in document["cases"]:
                    adversarial = "candidate" in case
                    if live and adversarial:
                        continue
                    payload = {**uploaded, "limit": 2, "question": case["question"]}
                    hits = client.post("/retrieve", headers=headers, json=payload)
                    hits.raise_for_status()
                    hits = hits.json()
                    if case["pages"]:
                        scores["retrieval_top1"][case["id"]] = bool(hits and hits[0]["page"] in case["pages"])
                    claims = []
                    if case["answer"] and hits:
                        index = next(
                            (hit["chunk_index"] for hit in hits if hit["page"] in case["pages"]), hits[0]["chunk_index"],
                        )
                        claims = [{
                            "chunk_index": 999 if case.get("invalid_index") else index,
                            "text": case.get("candidate", case["answer"]),
                            "quote": case.get("candidate_quote", case["quote"]),
                        }]
                    if live:
                        response = client.post("/answer", headers=headers, json=payload)
                    else:
                        with mock_answer(claims):
                            response = client.post("/answer", headers=headers, json=payload)
                    response.raise_for_status()
                    result = response.json()
                    scores["answer_outcome"][case["id"]] = result["status"] == case["expected"]
                    if case["expected"] == "answered":
                        scores["citation_page_and_passage"][case["id"]] = any(
                            citation["page"] in case["pages"]
                            and " ".join(case["quote"].split()).casefold() in " ".join(citation["quote"].split()).casefold()
                            for citation in result["citations"]
                        )
                        if live:
                            scores.setdefault("answer_key_fact", {})[case["id"]] = (
                                case["key_fact"].casefold() in result["answer"].casefold()
                            )
    return scores


async def evaluate_external():
    scores = {}
    async with httpx.AsyncClient() as client:
        for name, claim, passages, labels, expected in EXTERNAL_CASES:
            async def lookup(_client, provider, _query):
                return [
                    ExternalSource(provider=provider, title=f"Fixture {i}", url=f"https://example.invalid/{i}", excerpt=text)
                    for i, text in enumerate(passages) if provider == "Wikipedia"
                ]
            evidence = [
                {"source_index": i, "relationship": label, "quote": passages[i]}
                for i, label in enumerate(labels)
            ]
            with patch("verification.lookup", side_effect=lookup), patch.object(
                client, "post", return_value=model_response({"evidence": evidence}),
            ):
                result = await verify_claim(client, 0, claim)
            scores[name] = result.status == expected
    return scores


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Use local Ollama for PDF answers")
    args = parser.parse_args()
    scores = evaluate_documents(args.live)
    scores["external_verdict_with_fixture_model"] = asyncio.run(evaluate_external())
    print(json.dumps({
        "mode": "live_ollama_pdf" if args.live else "controlled_model_outputs",
        "scores": {
            name: {"correct": sum(results.values()), "total": len(results), "cases": results}
            for name, results in scores.items()
        },
    }, indent=2))


if __name__ == "__main__":
    main()
