import argparse
import asyncio
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from evaluate import account
from main import app
from verification import verify_claim


DATA = Path(__file__).with_name("real_pdf_cases.json")
EXTERNAL_SPOT_CHECKS = (
    ("BCD stands for Binary Coded Decimal", "supported"),
    ("The standard BCD definition requires a certified blue power cable", "insufficient_evidence"),
)


def canonical(text):
    return " ".join(re.findall(r"[^\W_]+", text.casefold()))


def contains(text, target):
    return f" {canonical(target)} " in f" {canonical(text)} "


def score(rows):
    labels = ("answered", "insufficient_evidence")
    answered = [row for row in rows if row["expected"] == "answered"]
    f1 = []
    for label in labels:
        tp = sum(row["expected"] == row["prediction"] == label for row in rows)
        fp = sum(row["expected"] != label == row["prediction"] for row in rows)
        fn = sum(row["expected"] == label != row["prediction"] for row in rows)
        denominator = 2 * tp + fp + fn
        f1.append(2 * tp / denominator if denominator else 0)
    return {
        "cases": len(rows),
        "macro_f1_answerability": sum(f1) / len(f1) if rows else None,
        "false_refusal_rate": sum(row["prediction"] == "insufficient_evidence" for row in answered) / len(answered) if answered else None,
        "retrieval_top1": [sum(row["top1_gold_page"] for row in answered), len(answered)],
        "answer_key_match": [sum(row["answer_key_match"] for row in answered), len(answered)],
        "citation_anchor_match": [sum(row["citation_anchor_match"] for row in answered), len(answered)],
        "errors": sum(row["prediction"] == "error" for row in rows),
        "confusion": {f"{expected} / {predicted}": count for (expected, predicted), count in
                      Counter((row["expected"], row["prediction"]) for row in rows).items()},
    }


def evaluate(docs, pdf_dir, local_pdf):
    rows = []
    with TemporaryDirectory() as temporary, patch("auth.DATABASE", Path(temporary) / "benchmark.sqlite3"):
        with TestClient(app) as client:
            headers = account(client)
            for doc in docs:
                path = local_pdf if doc["url"] is None else pdf_dir / doc["file"]
                data = path.read_bytes()
                if hashlib.sha256(data).hexdigest() != doc["sha256"]:
                    raise ValueError(f"PDF revision mismatch for {doc['id']}")
                upload = client.post("/upload", files={"file": (doc["file"], data, "application/pdf")}, headers=headers)
                upload.raise_for_status()
                uploaded = upload.json()
                for case in doc["cases"]:
                    expected = "answered" if case["answer_key"] else "insufficient_evidence"
                    body = {**uploaded, "question": case["question"], "limit": 3}
                    retrieved = client.post("/retrieve", json=body, headers=headers)
                    response = client.post("/answer", json=body, headers=headers)
                    hits = retrieved.json() if retrieved.is_success else []
                    answer = response.json() if response.is_success else {}
                    prediction = answer.get("status", "error")
                    rows.append({
                        **case, "document": doc["id"], "split": doc["split"],
                        "expected": expected, "prediction": prediction, "http_status": response.status_code,
                        "top1_gold_page": bool(hits and hits[0]["page"] in case["pages"]),
                        "answer_key_match": bool(case["answer_key"] and contains(answer.get("answer", ""), case["answer_key"])),
                        "citation_anchor_match": bool(case["evidence_anchor"] and any(
                            cite["page"] in case["pages"] and contains(cite["quote"], case["evidence_anchor"])
                            for cite in answer.get("citations", [])
                        )),
                        "answer": answer.get("answer"),
                        "cited_pages": [cite["page"] for cite in answer.get("citations", [])],
                    })
                    print(f'{case["id"]}: {expected} -> {prediction}', flush=True)
    return rows


async def external_checks():
    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(*(
            verify_claim(client, index, claim) for index, (claim, _) in enumerate(EXTERNAL_SPOT_CHECKS)
        ))
    return [
        {**result.model_dump(), "expected": expected, "provider_outage": "unavailable" in result.reason.lower()}
        for result, (_, expected) in zip(results, EXTERNAL_SPOT_CHECKS, strict=True)
    ]


def write_reports(output, docs, rows, external, split):
    output.mkdir(parents=True, exist_ok=True)
    metrics = score(rows)
    report = {
        "model": "qwen3:4b", "split": split, "metrics": metrics,
        "documents": [{k: d[k] for k in ("id", "title", "split", "layout", "url")} for d in docs],
        "cases": rows, "external_spot_checks": external,
        "by_case_type": {
            tag: score([row for row in rows if row["tag"] == tag])
            for tag in sorted({row["tag"] for row in rows})
        },
    }
    (output / "evidencelens-evaluation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    def percent(key):
        number = metrics[key]
        return f"{number:.1%}" if number is not None else "Unavailable"
    lines = [
        "# EvidenceLens evaluation", "",
        f"Local Ollama qwen3:4b Â· {split} split Â· {len(docs)} PDFs Â· {len(rows)} questions", "",
        "| Metric | Result |", "| --- | ---: |",
        f'| Macro-F1 for answer versus abstain | {percent("macro_f1_answerability")} |',
        f'| False Refusal Rate on answerable questions | {percent("false_refusal_rate")} |',
    ]
    for label, key in (("Top retrieval result has a labeled page", "retrieval_top1"),
                       ("Answer contains the labeled key", "answer_key_match"),
                       ("Citation contains the labeled anchor on a gold page", "citation_anchor_match")):
        passed, total = metrics[key]
        lines.append(f"| {label} | {passed}/{total} |")
    lines += [
        f'| HTTP errors | {metrics["errors"]} |', "",
        "Answerability scores measure the API's answer/abstain decision. Answer keys use normalized text matching. "
        "Citation scores require the expected page and anchor. The benchmark is small, uses a document-level split, "
        "and has no independent human adjudication of generated paraphrases. Three of the ten PDFs are held out. "
        "The other seven belong to the development split. Live provider checks are separate spot checks and "
        "do not contribute to the PDF Macro-F1 score.", "",
        "## Answerable questions by type", "",
        "| Type | Labeled answer found | Labeled citation found |", "| --- | ---: | ---: |",
    ]
    for tag, group in report["by_case_type"].items():
        hits, total = group["answer_key_match"]
        cite_count, _ = group["citation_anchor_match"]
        if total:
            lines.append(f"| {tag} | {hits}/{total} | {cite_count}/{total} |")
    lines += ["", "## Live external verification spot checks", "",
        "| Claim | Expected | Observed | Coverage |", "| --- | --- | --- | --- |",
    ]
    for result in external:
        sources = ", ".join(f'[{source["provider"]}]({source["url"]})' for source in result["sources"])
        details = sources or "No cited source"
        lines.append(f'| {result["claim"]} | {result["expected"]} | {result["status"]} | {details}. {result["reason"]} |')
    lines += ["", "## Documents scored", ""]
    for doc in docs:
        title = doc["title"]
        source = f" [{title}]({doc['url']})" if doc["url"] else f" {title}"
        lines.append(f"- {doc['layout'].capitalize()}.{source}")
    lines += ["", "Per-question predictions, answer keys, citation pages, and confusion counts are in the JSON report."]
    (output / "evidencelens-evaluation.md").write_text("\n".join(lines)+"\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf-dir", type=Path, required=True)
    parser.add_argument("--local-pdf", type=Path, default=Path.home() / "Downloads" / "DDCO report 2.pdf")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--split", choices=("development", "held_out", "all"), default="held_out")
    args = parser.parse_args()
    docs = [doc for doc in json.loads(DATA.read_text(encoding="utf-8")) if args.split == "all" or doc["split"] == args.split]
    rows = evaluate(docs, args.pdf_dir, args.local_pdf)
    write_reports(args.output, docs, rows, asyncio.run(external_checks()), args.split)


if __name__ == "__main__":
    main()
