import json

from evaluate_analyzer_real import DATA, contains, groups, score


def test_real_analyzer_manifest_separates_documents_and_controlled_cases():
    dev, held = [json.loads((DATA / f"{split}.json").read_bytes()) for split in ("development", "held_out")]
    assert {d["id"] for d in dev["documents"]}.isdisjoint(d["id"] for d in held["documents"])
    assert {d["sha256"] for d in dev["documents"]}.isdisjoint(d["sha256"] for d in held["documents"])
    assert sum(len(m["documents"]) for m in (dev, held)) == 10
    assert sum(len(m["cases"]) for m in (dev, held)) == 64
    for manifest in (dev, held):
        for _, cases, documents in groups(manifest):
            if len(documents) == 1:
                assert len(cases) == 6
                assert {c["label"] for c in cases} == {"supported", "contradicted", "insufficient_evidence"}
            else:
                assert len(cases) == 1
                assert {e["relationship"] for e in cases[0]["evidence"]} == {"supported", "contradicted"}


def test_real_analyzer_scoring_penalizes_missing_extraction_without_erasing_retrieval():
    base = dict(label="supported", gold_evidence=[{}], gold_pages_retrieved=1, gold_anchors_retrieved=1)
    rows = [
        dict(base, matched=True, span_detected=True, pdf_verdict="supported", combined_verdict="contradicted",
             correct_citations=1, citation_count=1, gold_anchors_cited=1),
        dict(base, matched=False, span_detected=True, pdf_verdict="missing", combined_verdict="missing",
             correct_citations=0, citation_count=0, gold_anchors_cited=0),
    ]
    report = score(rows, extra=1)
    assert report["extraction_f1"] == 0.5
    assert report["source_span_detection"] == report["retrieval_anchor_recall"] == 1
    assert report["pdf"]["accuracy"] == report["pdf"]["false_refusal_rate"] == 0.5
    assert report["combined"]["accuracy"] == 0
    assert report["citation_precision"] == 1
    assert report["citation_recall"] == 0.5
    assert contains("The model uses Text-Inﬁlling.", "text infilling")
    assert not contains("Report: 138.2 BLEU", "38.2 BLEU")
