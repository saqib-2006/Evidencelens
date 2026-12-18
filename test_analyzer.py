import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from evaluate_analyzer import DATA, evaluate
from main import app
from verification import ClaimVerification


def test_analyze_requires_authentication_and_nonblank_content(tmp_path):
    with patch("auth.DATABASE", tmp_path / "auth.sqlite3"), TestClient(app) as client:
        assert client.post("/analyze", json={"content": "An assertion."}).status_code == 401
        headers = account(client)
        assert client.post("/analyze", headers=headers, json={"content": "   "}).status_code == 422
        invalid = {"name": "notes.pdf", "chunks": ["Text"], "chunk_pages": []}
        assert client.post("/analyze", headers=headers, json={"content": "An assertion.", "documents": [invalid]}).status_code == 422


def account(client):
    credentials = {"username": "analyzer-test", "password": "local-test-password"}
    assert client.post("/signup", json=credentials).status_code == 201
    return {"Authorization": "Bearer " + client.post("/login", json=credentials).json()["access_token"]}


def test_analysis_preserves_span_and_reports_external_outage(tmp_path):
    content = "🚀 The bridge opened in 2021. I like it."
    excerpt = "The bridge opened in 2021."
    async def model(_client, schema, _prompt, _payload):
        if schema.__name__ == "Extraction":
            return schema(claims=[{"text": excerpt, "source": excerpt}] * 2, excluded=["I like it."])
        return schema(evidence=[
            {"passage_index": 0, "relationship": "supported", "quote": excerpt},
            {"passage_index": 0, "relationship": "contradicted", "quote": "Invented quote"},
        ])

    outage = ClaimVerification(
        claim_index=0, claim=excerpt, status="insufficient_evidence", reason="Search unavailable.",
    )
    with (
        patch("auth.DATABASE", tmp_path / "auth.sqlite3"),
        patch("analyzer.structured", side_effect=model),
        patch("analyzer.verify_claim", new=AsyncMock(return_value=outage)),
        TestClient(app) as client,
    ):
        response = client.post("/analyze", headers=account(client), json={
            "content": content, "verify_external": True,
            "documents": [{"name": "bridge.pdf", "chunks": [excerpt], "chunk_pages": [4]}],
        })
    assert response.status_code == 200
    data = response.json()
    assert data["content"] == content
    assert data["summary"]["total_factual_claims"] == 1
    assert data["summary"]["supported"] == {"count": 1, "percentage": 100}
    assert data["summary"]["nonfactual_count"] == 1
    assert data["external_verification_status"] == "attempted"
    claim = data["claims"][0]
    assert content[claim["span"]["start"]:claim["span"]["end"]] == excerpt
    assert claim["verdict"] == "supported"
    assert claim["document_evidence"] == [
        {"document_index": 0, "document": "bridge.pdf", "page": 4, "quote": excerpt, "relationship": "supported"}
    ]
    assert claim["external_verification"]["reason"] == "Search unavailable."


def test_controlled_analyzer_evaluation():
    report = asyncio.run(evaluate(DATA, live=False))
    assert report["extraction_f1"] == report["macro_f1"] == report["citation_accuracy"] == 1
    assert report["false_hallucination_detection_rate"] == 0
    assert report["percentage_mae_points"] == {"supported": 0, "contradicted": 0, "insufficient_evidence": 0}


def test_percentage_denominator_is_total_factual_claims():
    from analyzer import summarize

    result = summarize(["supported", "contradicted", "supported", "insufficient_evidence"], 2)
    assert result.total_factual_claims == 4
    assert result.nonfactual_count == 2
    assert [result.supported.percentage, result.contradicted.percentage, result.unverified.percentage] == [50, 25, 25]
    assert summarize([], 1).unverified.percentage == 0
@pytest.mark.parametrize(("claim", "reference", "expected"), [
    ("The airport bus lasts 35 minutes.",
     "The airport bus leaves at noon. The museum tour lasts 35 minutes.", None),
    ("The Atlas battery weighs 12 kilograms.",
     "The Atlas battery operates at 12 volts and weighs 15 kilograms.", "contradicted"),
    ("The archive opened the east wing in 2012.",
     "The archive opened the west wing in 2012.", None),
    ("The archive opened the east wing in 2012.",
     "The archive opened the east wing in 2014.", "contradicted"),
    ("The stadium tour lasts 30 minutes on Friday.",
     "The stadium tour lasts 30 minutes on Saturday.", None),
    ("The stadium tour lasts 30 minutes on Friday.",
     "On Friday, the stadium tour lasts 30 minutes.", "supported"),
    ("The valve operates at 40 psi.",
     "The valve operates at 40 psi if the auxiliary pump is running.", None),
    ("The dial measures 40 percent.", "The dial measures 40 degrees.", None),
    ("The north tank holds seven liters.", "The north tank holds 7 liters.", "supported"),
    ("The pump operates at 12 volts.", "The pump does not operate at 12 volts.", None),
])
def test_quantitative_evidence_checks_complete_relationship(claim, reference, expected):
    from analyzer import Passage, validated_evidence, Assessment

    passage = Passage(document_index=0, document="Reference", page=4, text=reference)
    assessment = Assessment(evidence=[{"passage_index": 0, "relationship": "supported", "quote": reference}])
    evidence = validated_evidence(claim, [passage], assessment)
    assert [item.relationship for item in evidence] == ([expected] if expected else [])
    assert all(item.quote in reference and item.page == 4 for item in evidence)


def test_extraction_recovers_missing_and_rewritten_quantitative_clauses():
    from analyzer import Extraction, validated_extraction

    content = "The archive opened in 2018. The crane operates at 48 volts and weighs 3 tons."
    extraction = Extraction(
        claims=[{"text": "The archive opened in 2:18.", "source": "The archive opened in 2018."}],
        excluded=["The crane operates at 48 volts and weighs 3 tons."],
    )
    claims, excluded = validated_extraction(content, extraction)
    assert [claim for claim, _ in claims] == [
        "The archive opened in 2018.", "The crane operates at 48 volts.", "The crane weighs 3 tons.",
    ]
    assert all(content[span.start:span.end] == span.text for _, span in claims)
    assert excluded == []


def test_analyzer_rejects_external_duration_attributed_to_another_entity():
    from analyzer import AnalyzeRequest, analyze_content

    claim = "The airport bus lasts 35 minutes."
    verification = ClaimVerification(
        claim_index=0, claim=claim, status="supported", reason="External result",
        sources=[{
            "provider": "Wikipedia", "title": "Transport", "url": "https://example.com",
            "excerpt": "The museum tour lasts 35 minutes.", "relationship": "supported",
        }],
    )
    with patch("analyzer.verify_claim", new=AsyncMock(return_value=verification)):
        result = asyncio.run(analyze_content(
            AnalyzeRequest(content=claim, verify_external=True), lambda *_: [],
        ))
    assert result.claims[0].verdict == "insufficient_evidence"
    assert result.claims[0].external_verification.status == "insufficient_evidence"
    assert result.claims[0].external_verification.sources == []


def test_analyzer_keeps_external_proposal_year_for_the_right_entity():
    from analyzer import AnalyzeRequest, analyze_content

    claim = "The Harbor Protocol was first proposed in 2020."
    source = {"provider": "Wikipedia", "title": "Protocols", "url": "https://example.com"}
    verification = ClaimVerification(
        claim_index=0, claim=claim, status="insufficient_evidence", reason="External sources disagree.",
        sources=[
            {**source, "excerpt": claim, "relationship": "supported"},
            {**source, "excerpt": "The Lakeside Protocol was first proposed in 2021.", "relationship": "contradicted"},
        ],
    )
    with patch("analyzer.verify_claim", new=AsyncMock(return_value=verification)):
        result = asyncio.run(analyze_content(AnalyzeRequest(content=claim, verify_external=True), lambda *_: []))
    checked = result.claims[0].external_verification
    assert checked.status == result.claims[0].verdict == "supported"
    assert [item.excerpt for item in checked.sources] == [claim]
    assert "disagree" not in checked.reason


def test_contextual_relations_require_the_referenced_entity():
    from analyzer_relations import contextual_claim, contextual_quotes

    year = contextual_claim("The Atlas method was first proposed in 2021.")
    assert list(contextual_quotes(year, "The Cedar method was first proposed in 2021.")) == []
    assert list(contextual_quotes(year, "The Atlas method was first proposed in 2020.")) == [
        ("The Atlas method was first proposed in 2020", "contradicted")
    ]
    name = contextual_claim("The more reproducible version of Delta is called Delta++.")
    assert list(contextual_quotes(name, "The more reproducible version is called Delta++.")) == []
    assert list(contextual_quotes(name, "Delta is not reproducible. The\nmore reproducible version is called Delta++.")) == [
        ("Delta is not reproducible. The\nmore reproducible version is called Delta++", "supported")
    ]


def test_numeric_assessment_checks_values_and_keeps_units_distinct():
    from analyzer import numeric_quote_matches

    assert numeric_quote_matches("The model uses 632 million parameters in Table 1.",
                                 "The model uses 632M parameters.", "supported")
    assert numeric_quote_matches("The error rate was 4.5 percent.",
                                 "The error rate was 3.57%.", "contradicted")
    assert not numeric_quote_matches("The error rate was 4.5 percent.",
                                     "The error rate was 4.5%.", "contradicted")
    assert not numeric_quote_matches("The model weighs 24 kilograms.",
                                     "The temperature was 25 degrees.", "contradicted")
    assert not numeric_quote_matches("The error rate was 4.5 percent.",
                                     "The error rate improved.", "supported")

    assert not numeric_quote_matches("The base model scored 38.1 BLEU.",
                                     "The big model scored 41.8 BLEU.", "contradicted")
    assert not numeric_quote_matches("The electricity bill was 600 dollars.",
                                     "Training took 3.5 days.", "contradicted")
    assert numeric_quote_matches("The electricity bill was 600 dollars.",
                                 "The electricity bill was $500.", "contradicted")


def test_contradiction_quote_requires_named_scope_and_serial_number():
    from analyzer import declares_same_scope

    assert not declares_same_scope("The paper reports a GenEval score of 0.85.", "The Inception score was 2.5.")
    assert not declares_same_scope("The paper gives a serial number of AX100.", "Table 1 lists training examples.")
    assert not declares_same_scope("The paper reports 90 percent on Humanity's Last Exam.",
                                   "PIQA shows shallow scaling and 10% lower performance.")
    assert not declares_same_scope("The paper reports a BLEU of 28.4 on English-to-German.",
                                   "The paper reports a BLEU of 41.8 on English-to-French.")
    assert declares_same_scope("The abstract reports an F1 score of 91 on the SQuAD v2.0 test set.",
                               "SQuAD v2.0 Test F1 to 83.1.")


def test_conflicting_sources_assessed_independently():
    from analyzer import Assessment, Passage, assess_document_sources, verdict_for

    claim = "The committee endorsed the proposal."
    passages = [
        Passage(document_index=0, document="Minutes", page=1, text=claim),
        Passage(document_index=1, document="Memo", page=3, text="The committee rejected the proposal."),
    ]
    async def model(_client, schema, _prompt, payload):
        assert schema is Assessment and len(payload["passages"]) == 1
        passage = payload["passages"][0]
        return Assessment(evidence=[{"passage_index": 0, "quote": passage["text"],
                                     "relationship": ("supported", "contradicted")[passage["document_index"]]}])
    with patch("analyzer.structured", side_effect=model):
        evidence = asyncio.run(assess_document_sources(None, claim, passages, False))
    assert [(item.document, item.page) for item in evidence] == [("Minutes", 1), ("Memo", 3)]
    assert verdict_for(evidence, None)[0] == "insufficient_evidence"


def test_contradiction_retries_with_passages_that_name_the_metric():
    from analyzer import Assessment, Passage, assess_document_sources

    claim = "The paper reports a GLUE score of 81."
    wrong = "The paper reports a F1 score of 84."
    right = "The GLUE score was 82."
    passages = [Passage(document_index=0, document="Paper", page=i, text=text)
                for i, text in enumerate((wrong, right), 1)]

    async def model(_client, schema, _prompt, payload):
        assert schema is Assessment
        quote = wrong if len(payload["passages"]) == 2 else right
        return Assessment(evidence=[{"passage_index": 0, "quote": quote, "relationship": "contradicted"}])

    with patch("analyzer.structured", side_effect=model) as judge:
        evidence = asyncio.run(assess_document_sources(None, claim, passages, True))
    assert judge.await_count == 2
    assert [(item.page, item.quote) for item in evidence] == [(2, right)]


def test_parallel_measurement_source_quotes_preserve_scope():
    from analyzer import Passage, parallel_measurement_evidence

    claim = "The system reports a score of 80.5 on Trial A."
    sources = [Passage(document_index=i, document=str(i), page=1, text=text) for i, text in enumerate((
        claim, "The system reports a score of 85.5 on Trial A.",
        "The system reports a score of 85.5 on Trial B.",
    ))]
    assert [(item.document_index, item.relationship) for item in parallel_measurement_evidence(claim, sources)] == [
        (0, "supported"), (1, "contradicted"),
    ]


def test_partial_effect_does_not_support_total_elimination():
    from analyzer import Assessment, Passage, validated_evidence, verdict_for

    claim = "The filter completely eliminates noise."
    passages = [
        Passage(document_index=0, document="Report", page=1, text="The filter helps reduce noise."),
        Passage(document_index=0, document="Report", page=5, text="The filter does not prevent noise."),
    ]
    assessment = Assessment(evidence=[
        {"passage_index": 0, "relationship": "supported", "quote": passages[0].text},
        {"passage_index": 1, "relationship": "contradicted", "quote": passages[1].text},
    ])
    evidence = validated_evidence(claim, passages, assessment)
    assert [(item.relationship, item.page) for item in evidence] == [("contradicted", 5)]
    assert verdict_for(evidence, None)[0] == "contradicted"


def test_unrelated_unitless_numbers_are_not_counterevidence():
    from analyzer import numeric_quote_matches

    claim = "The reader consumes 200 milliamp-hours."
    assert not numeric_quote_matches(claim, "The reader has 32 layers and 128 heads.", "contradicted")
    assert numeric_quote_matches(claim, "The reader consumes 150 mAh.", "contradicted")
    assert not numeric_quote_matches("The rate rose by 5 percentage points.",
                                     "The rate rose by 5 percent.", "supported")


def test_extraction_retries_only_unrepresented_sentences():
    from analyzer import AnalyzeRequest, Extraction, analyze_content

    first = "The telescope uses mirrors."
    second = "The archive stores photographs."
    content = first + " " + second
    calls = []

    async def model(_client, schema, _system, data):
        assert schema is Extraction
        calls.append(data["content"])
        phrase = first if len(calls) == 1 else second
        return schema(claims=[{"text": phrase, "source": phrase}], excluded=[])

    with patch("analyzer.structured", side_effect=model):
        result = asyncio.run(analyze_content(AnalyzeRequest(content=content), lambda *_: []))
    assert calls == [content, second]
    assert [claim.text for claim in result.claims] == [first, second]
    assert result.conclusion.extraction_complete


def test_multiplicative_quote_recovery_uses_exact_source_and_retains_modality():
    from analyzer import Assessment, IndexedAssessment, Passage, assess_document_sources

    text = "The retrieval model uses local context. A 25-time smaller network can get comparable perplexity."
    passages = [Passage(document_index=0, document="paper.pdf", page=4, text=text)]

    async def model(_client, schema, _system, data):
        if schema is Assessment:
            return schema(evidence=[{"passage_index": 0, "relationship": "supported",
                                     "quote": "A 2:5-time smaller network can get comparable perplexity."}])
        assert schema is IndexedAssessment
        assert data["passages"][0]["text"] == text
        return schema(evidence=[{"passage_index": 0, "relationship": "supported"}])

    with patch("analyzer.structured", side_effect=model):
        evidence = asyncio.run(assess_document_sources(
            None, "The retrieval model can achieve comparable perplexity with a network 25 times smaller.", passages, True,
        ))
        unconditional = asyncio.run(assess_document_sources(
            None, "The retrieval model achieves comparable perplexity with a network 25 times smaller.", passages, True,
        ))
    assert [(item.page, item.quote) for item in evidence] == [(4, text)]
    assert unconditional == []


def test_overall_conclusion_covers_successful_empty_and_uncertain_extraction():
    from analyzer import ClaimResult, Span, overall_conclusion

    source = "The filter reduces noise."
    span = Span(start=0, end=len(source), text=source)
    claim = ClaimResult(text=source, span=span, verdict="supported", explanation="Checked.",
                        document_evidence=[], external_verification=None)
    assert overall_conclusion(source, [claim], []).verdict == "not_detected"
    assert overall_conclusion(source + " Another detail.", [claim], []).verdict == "inconclusive"
    assert overall_conclusion(source, [], []).verdict == "inconclusive"
    assert overall_conclusion(source, [], [span]).verdict == "not_applicable"
    opposite = claim.model_copy(update={"verdict": "contradicted"})
    assert overall_conclusion(source + " Another detail.", [opposite], []).verdict == "detected"


def test_comparison_requires_both_entities_and_resolves_adjacent_context():
    from analyzer import Passage, comparison, comparison_evidence

    claim = comparison("The west chamber contains fewer particles than the east chamber.")
    first = "The west chamber contains mostly particles."
    document = Passage(document_index=0, document="Notes", page=3, text=first)
    assert comparison_evidence(claim, [document]) == []
    text = first + " The east chamber, which is sealed, contains fewer particles."
    evidence = comparison_evidence(claim, [document.model_copy(update={"text": text})])
    assert [(item.relationship, item.page, item.quote) for item in evidence] == [
        ("contradicted", 3, text),
    ]


def test_standalone_preference_is_excluded_but_mixed_claim_is_retained():
    from analyzer import Extraction, pure_preference, validated_extraction

    assert pure_preference("I love learning about artificial intelligence.")
    mixed = "I like the device because it weighs 6 kilograms."
    assert not pure_preference(mixed)
    result = Extraction(claims=[{"text": "It weighs 6 kilograms.", "source": mixed}], excluded=[])
    claims, excluded = validated_extraction(mixed, result)
    assert [claim for claim, _ in claims] == ["It weighs 6 kilograms."]
    assert not excluded


def test_multiplicative_quantity_accepts_hyphenated_source_form():
    from analyzer import numeric_quote_matches
    assert numeric_quote_matches("The model can use a network 25 times smaller.",
                                 "A 25-time smaller network can be used.", "supported")
