from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_home():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "running"


def test_question_too_short():
    response = client.post("/ask", json={"question": "hi"})
    assert response.status_code == 422


def test_question_too_long():
    long_question = "a" * 2001
    response = client.post("/ask", json={"question": long_question})
    assert response.status_code == 422


def test_valid_question():
    with patch("main.httpx.AsyncClient") as mocked_client:
        ollama = mocked_client.return_value.__aenter__.return_value
        ollama.post = AsyncMock(return_value=httpx.Response(
            200,
            request=httpx.Request("POST", "http://localhost:11434/api/generate"),
            json={"response": "FastAPI is a Python web framework."},
        ))
        response = client.post("/ask", json={"question": "What is FastAPI?"})
    assert response.status_code == 200
    data = response.json()
    assert data["question"] == "What is FastAPI?"
    assert len(data["answer"]) > 0


@pytest.mark.parametrize(
    ("question", "expected", "quote"),
    [
        ("what does RAG stand for?", "RAG stands for Retrieval-augmented generation.", "Retrieval-augmented generation (RAG)"),
        ("what does rag stand for?", "RAG stands for Retrieval-augmented generation.", "Retrieval-augmented generation (RAG)"),
        ("What is RAG?", "Retrieval-augmented generation (RAG) is a technique that enables models to retrieve external information.",
         "Retrieval-augmented generation (RAG) is a technique that enables models to retrieve external information."),
        ("What is retrieval-augmented generation?", "Retrieval-augmented generation (RAG) is a technique that enables models to retrieve external information.",
         "Retrieval-augmented generation (RAG) is a technique that enables models to retrieve external information."),
    ],
)
def test_rag_definition_retrieves_and_cites_first_pdf_page(tmp_path, monkeypatch, question, expected, quote):
    from evaluation_fixtures import make_pdf

    monkeypatch.setattr("auth.DATABASE", tmp_path / "auth.sqlite3")
    account = {"username": "rag-regression", "password": "test-password-1"}
    assert client.post("/signup", json=account).status_code == 201
    token = client.post("/login", json=account).json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    pdf = make_pdf([
        "Retrieval-augmented generation (RAG) is a technique that enables models to retrieve external information.[1][2]",
        "RAG is a way of improving model performance. Retrieval-augmented generation is used in several applications.",
    ])
    upload = client.post("/upload", headers=headers, files={"file": ("rag.pdf", pdf, "application/pdf")})
    assert upload.status_code == 200
    document = upload.json()
    payload = {**document, "question": question, "verify_external": False}
    hits = client.post("/retrieve", headers=headers, json=payload)
    assert hits.status_code == 200
    assert hits.json()[0]["page"] == 1
    with patch("main.draft_and_review", side_effect=AssertionError("Explicit definitions should be cited directly")):
        response = client.post("/answer", headers=headers, json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "answered"
    assert data["answer"] == expected + " [p. 1]"
    assert data["external_verification"] is None
    assert len(data["citations"]) == 1
    citation = data["citations"][0]
    assert citation["page"] == 1
    assert citation["quote"] == quote
    assert citation["quote"] in document["chunks"][citation["chunk_index"]]


def test_pdf_footnote_markers_are_not_numerical_claims():
    from evidence_checks import supports_quantities

    assert supports_quantities("The model retrieves external information.[1][2]", "The model retrieves external information.")
    assert not supports_quantities("The pressure was 24 psi.[3]", "The pressure was 40 psi.")
