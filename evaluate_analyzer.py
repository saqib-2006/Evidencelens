"""Labeled regression evaluation of the Hallucination Analyzer."""
import argparse
import asyncio
import json
import re
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from analyzer import AnalyzeRequest, analyze_content
from main import analyzer_passages

LABELS = ("supported", "contradicted", "insufficient_evidence")
DATA = json.loads(Path(__file__).with_name("analyzer_cases.json").read_text(encoding="utf-8-sig"))


def key(text):
    # Normalize casing, punctuation, and a few written numbers used in the fixtures.
    text = re.sub(r"\bseven\b", "7", text.casefold())
    return " ".join(re.findall(r"[a-z0-9]+", text))


def ratio(numerator, denominator):
    return numerator / denominator if denominator else 0


def metrics(rows):
    tp = fp = fn = classified = correct = citations = citations_correct = 0
    false_contradictions = noncontradicted = 0
    confusion = {gold: {pred: 0 for pred in (*LABELS, "missing")} for gold in LABELS}
    errors = {label: [] for label in LABELS}
    for case, result in rows:
        gold = {key(text): label for text, label in case["gold"]}
        pred = {key(item.text): item for item in result.claims}
        matches = gold.keys() & pred.keys()
        tp += len(matches)
        fp += len(pred.keys() - gold.keys())
        fn += len(gold.keys() - pred.keys())
        for text, expected in gold.items():
            actual = pred[text].verdict if text in pred else "missing"
            confusion[expected][actual] += 1
            classified += actual != "missing"
            correct += actual == expected
            noncontradicted += expected != "contradicted"
            false_contradictions += expected != "contradicted" and actual == "contradicted"
        for text in pred.keys() - gold.keys():
            noncontradicted += 1
            false_contradictions += pred[text].verdict == "contradicted"
        for text, claim in pred.items():
            refs = case.get("references", [case.get("reference", "")])
            for cite in claim.document_evidence:
                citations += 1
                expected = gold.get(text)
                # Both opposing passages are gold for the deliberately conflicting case.
                relation = (("supported", "contradicted")[cite.document_index]
                            if case["id"] == "conflict" and cite.document_index < 2 else expected)
                anchors = {key(claim): anchor for claim, anchor in case.get("anchors", {}).items()}
                anchor = anchors.get(text)
                citations_correct += (
                    (not anchor or key(anchor) in key(cite.quote))
                    and relation == cite.relationship and cite.page == case["page"]
                    and cite.document_index < len(refs) and cite.quote in refs[cite.document_index]
                )
        actual = Counter(item.verdict for item in result.claims)
        expected = Counter(gold.values())
        for label in LABELS:
            errors[label].append(abs(100 * ratio(actual[label], len(pred)) - 100 * ratio(expected[label], len(gold))))

    per_class = {}
    for label in LABELS:
        true_positive = confusion[label][label]
        predicted = sum(confusion[gold][label] for gold in LABELS)
        predicted += sum(item.verdict == label and key(item.text) not in {key(text) for text, _ in case["gold"]}
                         for case, result in rows for item in result.claims)
        actual = sum(confusion[label].values())
        per_class[label] = {
            "precision": ratio(true_positive, predicted), "recall": ratio(true_positive, actual),
            "f1": ratio(2 * true_positive, predicted + actual),
        }
    return {
        "extraction_precision": ratio(tp, tp + fp), "extraction_recall": ratio(tp, tp + fn),
        "extraction_f1": ratio(2 * tp, 2 * tp + fp + fn),
        "classification_accuracy_matched": ratio(correct, classified),
        "end_to_end_classification_accuracy": ratio(correct, classified + fn),
        "per_class": per_class,
        "macro_f1": ratio(sum(item["f1"] for item in per_class.values()), len(LABELS)),
        "confusion_matrix": confusion,
        "citation_accuracy": ratio(citations_correct, citations) if citations else None,
        "citation_counts": [citations_correct, citations],
        "false_hallucination_detection_rate": ratio(false_contradictions, noncontradicted),
        "percentage_mae_points": {label: ratio(sum(values), len(values)) for label, values in errors.items()},
        "latency_ms": [result.processing_ms for _, result in rows],
        "cases": [{"id": case["id"], "summary": result.summary.model_dump(),
                   "claims": [claim.model_dump() for claim in result.claims]} for case, result in rows],
    }


async def evaluate(cases, live):
    rows = []
    for case in cases:
        references = case.get("references", [case.get("reference", "")])
        request = AnalyzeRequest(
            content=case["content"],
            documents=[{"name": f"Reference {i+1}", "chunks": [reference], "chunk_pages": [case["page"]]}
                       for i, reference in enumerate(references) if reference],
        )
        if live:
            result = await analyze_content(request, analyzer_passages)
        else:
            async def oracle(_client, schema, _system, data):
                if schema.__name__ == "Extraction":
                    return schema(claims=[{"text": claim, "source": case["content"]} for claim, _ in case["gold"]],
                                  excluded=case.get("excluded", []))
                verdict = dict(case["gold"])[data["claim"]]
                evidence = []
                if case["id"] == "conflict":
                    evidence = [{"passage_index": index, "quote": passage["text"],
                                 "relationship": ("supported", "contradicted")[passage["document_index"]]}
                                for index, passage in enumerate(data["passages"])]
                elif verdict != "insufficient_evidence":
                    anchor = case.get("anchors", {}).get(data["claim"], "")
                    passage = data["passages"][0]["text"]
                    quote = next((sentence.strip() for sentence in re.split(r"(?<=\.)\s+", passage)
                                  if anchor and anchor in sentence), passage)
                    evidence = [{"passage_index": 0, "quote": quote, "relationship": verdict}]
                return schema(evidence=evidence)
            with patch("analyzer.structured", side_effect=oracle):
                result = await analyze_content(request, analyzer_passages)
        rows.append((case, result))
    return metrics(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use the configured local Ollama model")
    parser.add_argument("--case", action="append")
    parser.add_argument("--dataset", type=Path, default=Path(__file__).with_name("analyzer_cases.json"))
    args = parser.parse_args()
    data = json.loads(args.dataset.read_text(encoding="utf-8-sig"))
    if args.case and set(args.case) - {case["id"] for case in data}:
        parser.error("--case includes an ID outside the selected dataset")
    cases = [case for case in data if not args.case or case["id"] in args.case]
    print(json.dumps({"mode": "live" if args.live else "controlled", **asyncio.run(evaluate(cases, args.live))}, indent=2))
