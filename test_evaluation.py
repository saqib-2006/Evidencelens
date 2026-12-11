import asyncio

import pytest
from fastapi.testclient import TestClient

from evaluate import account, evaluate_documents, evaluate_external
from evaluation_fixtures import make_pdf
from evidence_checks import supports_quantities
from main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("auth.DATABASE", tmp_path / "auth.sqlite3")
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize("route", ["/upload", "/retrieve", "/answer"])
def test_protected_routes_require_session(client, route):
    response = client.post(route)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_signup_login_and_token_expiry(client, monkeypatch):
    credentials = {"username": "evaluation", "password": "test-password-for-local-evaluation"}
    now = 1000
    monkeypatch.setattr("auth.time.time", lambda: now)
    headers = account(client)
    assert client.post("/signup", json=credentials).status_code == 409
    assert client.post("/login", json={**credentials, "password": "wrong-password"}).status_code == 401
    body = {"question": "valve pressure", "chunks": ["valve pressure"], "chunk_pages": [3]}
    assert client.post("/retrieve", headers=headers, json=body).status_code == 200
    now += 8 * 60 * 60
    assert client.post("/retrieve", headers=headers, json=body).status_code == 401


def test_upload_errors_and_original_page_numbers(client):
    headers = account(client)
    for name, contents in [("bad.pdf", b"invalid"), ("blank.pdf", make_pdf([""])), ("text.txt", b"plain")]:
        assert client.post("/upload", headers=headers, files={"file": (name, contents)}).status_code == 400
    pdf = make_pdf(["", "Operating pressure is 40 psi."])
    response = client.post("/upload", headers=headers, files={"file": ("manual.pdf", pdf)})
    assert response.status_code == 200
    assert response.json()["chunk_pages"] == [2]
    invalid = {"question": "pressure", "chunks": ["Operating pressure is 40 psi."], "chunk_pages": []}
    assert client.post("/retrieve", headers=headers, json=invalid).status_code == 422


def test_labeled_pdfs():
    metrics = evaluate_documents(live=False)
    for component, results in metrics.items():
        assert results and all(results.values()), (component, results)


def test_external_verdicts():
    results = asyncio.run(evaluate_external())
    assert results and all(results.values()), results


@pytest.mark.parametrize(("claim", "quote", "expected"), [
    ("Pressure is 24 psi.", "24 valves at 40 psi.", False),
    ("Maximum pressure is 40 psi.", "Minimum pressure is 40 psi.", False),
    ("Add three outputs.", "The adapter adds 3 outputs.", True),
    ("Yield was 40%.", "Yield was 40 units.", False),
    ("Yield was 40%.", "Yield was 40%.", True),
    ("The model scored 28.4 on WMT.", "The WMT score was 28.4.", True),
    ("GPT-3 has 175 billion parameters.", "We train GPT-3, a model with 175 billion parameters.", True),
])
def test_quantities_preserve_units_and_bounds(claim, quote, expected):
    assert supports_quantities(claim, quote) is expected

def test_review_rejects_cited_but_unresponsive_answer(client):
    from evaluation_fixtures import mock_answer

    headers = account(client)
    quote = "Before servicing the pump, disconnect its power supply."
    payload = {"question": "What is the pump warranty?", "chunks": [quote], "chunk_pages": [2]}
    claims = [{"text": quote, "chunk_index": 0, "quote": quote}]
    with mock_answer(claims, review_supported=False):
        response = client.post("/answer", headers=headers, json=payload)
    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_evidence"


def test_orchard_repairs_quote_before_review(client):
    from evaluation_fixtures import mock_answer

    headers = account(client)
    original = "Willow Orchard uses drip irrigation to water apple trees."
    passage = original + " The trial compared drip and sprinkler irrigation."
    claims = [{
        "text": original,
        "chunk_index": 0,
        "quote": "Willow Orchard uses drip irrigation to water apple: The trial compared drip and sprinkler irrigation.",
    }]
    body = {
        "question": "What method does Willow Orchard use to water apple trees?",
        "chunks": [passage],
        "chunk_pages": [1],
    }
    with mock_answer(claims):
        response = client.post("/answer", headers=headers, json=body)
    assert response.status_code == 200
    assert response.json()["status"] == "answered"
    assert response.json()["citations"][0]["quote"] in passage
    assert original in response.json()["citations"][0]["quote"]
    with mock_answer(claims, review_supported=False):
        response = client.post("/answer", headers=headers, json=body)
    assert response.json()["status"] == "insufficient_evidence"


def test_explicit_expansion_does_not_create_a_false_conflict(monkeypatch):
    import httpx
    from evaluation_fixtures import model_response
    from verification import ExternalSource, verify_claim

    quotes = [
        "In computing, binary-coded decimal (BCD) represents each decimal digit.",
        "BCD (binary-coded decimal) is also the name of a character encoding.",
    ]

    async def lookup(client, provider, query):
        return [
            ExternalSource(provider=provider, title=f"Fixture {index}", url=f"https://example.invalid/{index}", excerpt=quote)
            for index, quote in enumerate(quotes) if provider == "Wikipedia"
        ]

    monkeypatch.setattr("verification.lookup", lookup)

    async def check():
        payload = {"evidence": [
            {"source_index": 0, "quote": quotes[0], "relationship": "supported"},
            {"source_index": 1, "quote": quotes[1], "relationship": "contradicted"},
        ]}
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request: model_response(payload))) as client:
            result = await verify_claim(client, 0, "BCD stands for Binary Coded Decimal")
        assert result.status == "supported"
        assert [source.relationship for source in result.sources] == ["supported", "supported"]

    asyncio.run(check())


def test_retrieval_matches_model_abbreviation_and_inflections(client):
    headers = account(client)
    body = {
        "question": "Which sequence-to-sequence model implements the generator?",
        "chunks": ["The model was evaluated with a generator.", "CedarNet is the seq2seq model implemented as generator."],
        "chunk_pages": [1, 3],
        "limit": 1,
    }
    response = client.post("/retrieve", headers=headers, json=body)
    assert response.status_code == 200
    assert [hit["page"] for hit in response.json()] == [3]


def test_fallback_does_not_return_comparators_score(client):
    from evaluation_fixtures import mock_answer

    headers = account(client)
    passage = "Taylor et al. reported 42 points. Our method had a score of 59 points."
    body = {"question": "What score did the paper report?", "chunks": [passage], "chunk_pages": [2]}
    claims = [{"chunk_index": 0, "quote": "Taylor et al. reported 42 points.", "text": "Taylor et al. reported 42 points."}]
    with mock_answer(claims, review_supported=False) as model:
        response = client.post("/answer", headers=headers, json=body)
        assert model.return_value.__aenter__.return_value.post.await_count == 3
    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_evidence"


def test_description_of_missing_evidence_is_an_abstention(client):
    from evaluation_fixtures import mock_answer

    headers = account(client)
    passage = "The translation training took twelve days."
    body = {"question": "What was the training electricity bill?", "chunks": [passage], "chunk_pages": [1]}
    claims = [{
        "chunk_index": 0,
        "quote": passage,
        "text": "The electricity bill is not mentioned in the provided passages.",
    }]
    with mock_answer(claims):
        response = client.post("/answer", headers=headers, json=body)
    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_evidence"


@pytest.mark.parametrize(("question", "passages", "pages", "expected"), [
    (
        "Which pre-trained sequence-to-sequence model implements the generator?",
        ["The system uses a seq2seq generator.", "2. Generator: Cedar\nThe generator transforms the context. We use Cedar-large with 400M parameters."],
        [1, 3], "Cedar-large",
    ),
    (
        "What FID score is reported on unconditional ToyImages in the abstract?",
        ["Abstract\nOn the unconditional ToyImages dataset, we obtain a FID score of 3.17. A competitor reported a FID score of 1.50."],
        [1], "3.17",
    ),
    (
        "What was the deepest residual net evaluated on ToyImages according to the abstract?",
        ["Abstract\nOn ToyImages we evaluate residual nets with a depth of up to 80 layers.\n1 Introduction\nSome other nets have a depth of up to 1000 layers."],
        [1], "80 layers",
    ),
    (
        "What FID score is reported on a different dataset in the abstract?",
        ["Abstract\nOn ToyImages, we obtain a FID score of 3.17."],
        [1], None,
    ),
    (
        "What rand-error did the paper report on the development challenge?",
        ["On the development challenge, Taylor et al. report a rand-error of 0.15."],
        [1], None,
    ),
    (
        "What FID score is reported on ToyImages?",
        ["On ToyImages we obtain a FID score of 3.17. On ToyImages we obtain a FID score of 4.29."],
        [1], None,
    ),
])
def test_reported_fact_recovery(question, passages, pages, expected):
    from extractive_recovery import extract_reported_fact

    result = extract_reported_fact(question, passages, pages)
    if expected is None:
        assert result is None
    else:
        assert expected in result.answer
        assert result.quote in passages[result.chunk_index]


def test_reported_fact_recovery_runs_only_after_abstention(client):
    from evaluation_fixtures import mock_answer

    headers = account(client)
    excerpt = "Abstract\nOn ToyImages we evaluate residual nets with a depth of up to 80 layers."
    body = {
        "question": "What was the deepest residual net evaluated on ToyImages according to the abstract?",
        "chunks": [excerpt],
        "chunk_pages": [1],
    }
    with mock_answer([]):
        result = client.post("/answer", headers=headers, json=body).json()
    assert result["status"] == "answered"
    assert "80 layers" in result["answer"]
    assert result["citations"][0]["quote"] in excerpt


@pytest.mark.parametrize("europe_status", [200, 503])
def test_literature_provider_failover(europe_status):
    import httpx
    from verification import lookup_literature

    calls = []

    def respond(request):
        calls.append(request.url.path)
        if request.url.host == "www.ebi.ac.uk":
            return httpx.Response(europe_status, json={"resultList": {"result": []}})
        if request.url.path.endswith("/esearch.fcgi"):
            assert request.url.params["retmax"] == "3"
            return httpx.Response(200, json={"esearchresult": {"idlist": ["12345"]}})
        assert request.url.params["id"] == "12345"
        return httpx.Response(200, text="""<PubmedArticleSet><PubmedArticle><MedlineCitation>
            <PMID>12345</PMID><Article><ArticleTitle>Article with <i>formatting</i></ArticleTitle>
            <Abstract><AbstractText>First <b>sentence</b>.</AbstractText>
            <AbstractText>Second sentence.</AbstractText></Abstract></Article>
            </MedlineCitation></PubmedArticle></PubmedArticleSet>""")

    async def check():
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            return await lookup_literature(client, "retrieval augmented generation")

    sources, used_pubmed = asyncio.run(check())
    if europe_status == 200:
        assert (sources, used_pubmed) == ([], False)
        assert len(calls) == 1
    else:
        assert used_pubmed and len(calls) == 3
        assert [(item.provider, item.url, item.excerpt) for item in sources] == [
            ("PubMed", "https://pubmed.ncbi.nlm.nih.gov/12345/", "First sentence. Second sentence.")
        ]
