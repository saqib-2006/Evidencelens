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


@pytest.fixture
def ask_headers(tmp_path, monkeypatch):
    monkeypatch.setattr("auth.DATABASE", tmp_path / "auth.sqlite3")
    account = {"username": "ask-test", "password": "test-password-1"}
    assert client.post("/signup", json=account).status_code == 201
    token = client.post("/login", json=account).json()["access_token"]
    return {"Authorization": "Bearer " + token}


def test_ask_requires_login():
    assert client.post("/ask", json={"question": "What is FastAPI?"}).status_code == 401


def test_question_too_short(ask_headers):
    response = client.post("/ask", headers=ask_headers, json={"question": "hi"})
    assert response.status_code == 422


def test_question_too_long(ask_headers):
    long_question = "a" * 2001
    response = client.post("/ask", headers=ask_headers, json={"question": long_question})
    assert response.status_code == 422


def test_valid_question(ask_headers):
    with patch("main.httpx.AsyncClient") as mocked_client:
        ollama = mocked_client.return_value.__aenter__.return_value
        ollama.post = AsyncMock(return_value=httpx.Response(
            200,
            request=httpx.Request("POST", "http://localhost:11434/api/generate"),
            json={"response": "FastAPI is a Python web framework."},
        ))
        response = client.post("/ask", headers=ask_headers, json={"question": "What is FastAPI?"})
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


def test_uploaded_pdf_is_persistent_and_account_scoped(tmp_path, monkeypatch):
    from evaluation_fixtures import make_pdf

    monkeypatch.setattr("auth.DATABASE", tmp_path / "accounts.sqlite3")
    owner = {"username": "pdf-owner", "password": "test-password"}
    other = {"username": "other-user", "password": "test-password"}
    for account in (owner, other):
        assert client.post("/signup", json=account).status_code == 201

    def headers_for(account):
        token = client.post("/login", json=account).json()["access_token"]
        return {"Authorization": "Bearer " + token}

    pdf = make_pdf(["A persistent source passage."])
    uploaded = client.post("/upload", headers=headers_for(owner),
                           files={"file": ("source.pdf", pdf, "application/pdf")})
    assert uploaded.status_code == 200
    document = uploaded.json()
    link = f"/documents/{document['id']}/pdf"
    new_session = headers_for(owner)
    assert client.get("/documents", headers=new_session).json() == [document]
    assert client.get(link, headers=new_session).content == pdf
    stranger = headers_for(other)
    assert client.get("/documents", headers=stranger).json() == []
    assert client.get(link, headers=stranger).status_code == 404
    assert client.get("/documents").status_code == 401


def test_answer_assembly_deduplicates_overlapping_claims_and_keeps_other_details():
    from main import AnswerCitation, distinct_answer_claims

    def item(text, page):
        return AnswerCitation(text=text, quote=text, chunk_index=page - 1, page=page)

    short = item("The model retrieves passages.", 1)
    repeated = item("The model retrieves passages. It then generates an answer.", 2)
    different = item("The passages come from a Wikipedia index.", 3)
    assert distinct_answer_claims([short, repeated, different, repeated]) == [repeated, different]


def test_caption_spliced_into_body_is_not_a_standalone_answer():
    from main import copied_layout_fragment

    quote = "Overview of the retrieval process\nwith the documents as context\noutput approach provides important information."
    assert copied_layout_fragment(" ".join(quote.split()), quote)
    assert not copied_layout_fragment("The model uses retrieved documents as context.", quote)


@pytest.mark.parametrize("port", [3000, 5173])
def test_signup_cors_preflight_accepts_local_frontend(port):
    origin = f"http://localhost:{port}"
    response = client.options("/signup", headers={
        "Origin": origin, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    })
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin


def test_answer_routes_unanswered_questions_and_keeps_pdf_evidence(ask_headers):
    from main import AnswerCitation, AnswerReview, IndexedExternalAnswer
    from verification import ExternalSource

    pdf = AnswerCitation(chunk_index=0, page=2, text="The archive opened in 2020.",
                         quote="The archive opened in 2020.")
    external = AnswerCitation(chunk_index=0, page=1, text="The telescope launched in 2021.",
                              quote="The telescope launched in 2021.")
    source = ExternalSource(provider="Test", title="Telescope", url="https://example.test/telescope",
                            excerpt=external.quote)
    payload = {"question": "When did the archive open, and when did the telescope launch?",
               "chunks": [pdf.quote], "chunk_pages": [2], "verify_external": True}
    with (
        patch("main.document_citations", new=AsyncMock(side_effect=[[pdf], []])) as document,
        patch("main.search_external", new=AsyncMock(return_value=([source], False, ""))) as search,
        patch("main.structured", new=AsyncMock(side_effect=[
            IndexedExternalAnswer(source_index=0, answer=external.text),
            AnswerReview(rationale="The cited text states the launch year.", supported_and_responsive=True),
        ])),
    ):
        response = client.post("/answer", headers=ask_headers, json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "answered"
    assert document.await_count == 2
    assert search.await_args.args[1] == "telescope launch"
    assert [citation["page"] for citation in data["citations"]] == [2]
    assert data["external_verification"][0]["sources"][0]["url"] == source.url


@pytest.mark.parametrize(("enabled", "unavailable", "status"), [
    (False, False, "insufficient_evidence"),
    (True, False, "insufficient_evidence"),
    (True, True, "provider_unavailable"),
])
def test_answer_respects_external_toggle_and_provider_status(ask_headers, enabled, unavailable, status):
    with patch("main.search_external", new=AsyncMock(return_value=([], unavailable, ""))) as search:
        response = client.post("/answer", headers=ask_headers, json={
            "question": "Who founded the archive?", "chunks": [], "chunk_pages": [],
            "verify_external": enabled,
        })
    assert response.json()["status"] == status
    assert search.await_count == int(enabled)
    assert response.json()["external_verification"] is None


def test_absence_wording_is_not_a_supported_answer():
    from main import ABSENCE

    assert ABSENCE.search("The tallest mountain above sea level is not mentioned in this passage.")
    assert not ABSENCE.search("The system does not support streaming inference.")


def test_mixed_answer_preserves_pdf_when_providers_fail(ask_headers):
    from main import AnswerCitation

    citation = AnswerCitation(chunk_index=0, page=2, text="The archive opened in 2020.",
                              quote="The archive opened in 2020.")
    with (
        patch("main.document_citations", new=AsyncMock(side_effect=[[citation], []])),
        patch("main.search_external", new=AsyncMock(return_value=([], True, "Providers unavailable."))),
    ):
        response = client.post("/answer", headers=ask_headers, json={
            "question": "When did the archive open, and who invented paper?",
            "chunks": [citation.quote], "chunk_pages": [citation.page], "verify_external": True,
        }).json()
    assert response["status"] == "partial"
    assert response["external_status"] == "provider_unavailable"
    assert response["unanswered_questions"] == ["who invented paper?"]
    assert response["citations"][0]["page"] == 2


def test_typo_ranking_requires_an_exact_anchor(ask_headers):
    payload = {
        "question": "How many vollts did silvr sensors record?",
        "chunks": ["Copper sensors recorded exactly 18 volts.", "Silver sensors recorded exactly 9 volts."],
        "chunk_pages": [1, 2],
    }
    hits = client.post("/retrieve", headers=ask_headers, json=payload).json()
    assert hits[0]["page"] == 2
    payload["question"] = "silvr vollts?"
    assert client.post("/retrieve", headers=ask_headers, json=payload).json() == []

def test_saved_scope_rejects_other_account_and_uses_sqlite(ask_headers):
    from evaluation_fixtures import make_pdf
    uploaded = client.post("/upload", headers=ask_headers,
                           files={"file": ("saved.pdf", make_pdf(["The telescope uses mirrors."]), "application/pdf")})
    assert uploaded.status_code == 200
    payload = {"question": "What does the telescope use?", "document_id": uploaded.json()["id"],
               "chunks": ["The telescope uses a fabricated lens."], "chunk_pages": [99]}
    mine = client.post("/retrieve", headers=ask_headers, json=payload)
    assert mine.json()[0]["page"] == 1
    assert "mirrors" in mine.json()[0]["text"]
    account = {"username": "other-vector-user", "password": "test-password-1"}
    assert client.post("/signup", json=account).status_code == 201
    token = client.post("/login", json=account).json()["access_token"]
    assert client.post("/retrieve", headers={"Authorization": "Bearer " + token}, json=payload).status_code == 404


def test_rrf_rewards_agreement_and_deduplicates():
    from hybrid_retrieval import fuse, scope
    assert fuse([0, 1, 1], [2, 1]) == [1, 0, 2]
    assert {item["key"]: item["match"]["value"] for item in scope(3, "doc", "digest")["must"]}["user_id"] == 3

def test_vector_index_retries_with_same_ids_and_owner_filter(monkeypatch):
    import json
    import hybrid_retrieval as h
    ids = []
    queries = []
    def qdrant(request):
        if request.url.path.endswith("/points/count"):
            queries.append(json.loads(request.content)["filter"])
            return httpx.Response(200, json={"result": {"count": 0}})
        if request.method == "PUT":
            ids.append(json.loads(request.content)["points"][0]["id"])
        return httpx.Response(200, json={})

    monkeypatch.setattr(h, "BASE", "http://127.0.0.1:6333")
    monkeypatch.setattr(h, "embed", lambda client, texts: [[1.0, 0.0] for _ in texts])
    with httpx.Client(transport=httpx.MockTransport(qdrant)) as local:
        h.index(local, 4, "saved-doc", ["source text"], [3], 2)
        h.index(local, 4, "saved-doc", ["source text"], [3], 2)
        h.index(local, 5, "saved-doc", ["source text"], [3], 2)
    assert ids[0] == ids[1] != ids[2]
    assert queries[0] == queries[1] != queries[2]
