"""Run the frozen, source-labeled Analyzer benchmark against full PDFs."""
import argparse
import asyncio
import hashlib
import json
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from statistics import median

import httpx
from fastapi import HTTPException
from pypdf import PdfReader

from analyzer import AnalyzeRequest, analyze_content, verdict_for
from evaluation_fixtures import make_pdf
from main import analyzer_passages, chunk_text, clean_text
from ollama_settings import OLLAMA_BASE_URL, OLLAMA_MODEL
from verification import verify_claim


DATA = Path(__file__).with_name("analyzer_benchmark")
LABELS = ("supported", "contradicted", "insufficient_evidence")


def normalized(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    return tuple(re.findall(r"[^\W_]+", text))


def contains(text, target):
    return " " + " ".join(normalized(target)) + " " in " " + " ".join(normalized(text)) + " "


def sha(data):
    return hashlib.sha256(data).hexdigest()


def open_pdf(data, name):
    pages = [clean_text(page.extract_text() or "") for page in PdfReader(BytesIO(data)).pages]
    indexed = [(i, chunk) for i, body in enumerate(pages, 1) for chunk in chunk_text(body)]
    return {"name": name, "chunks": [chunk for _, chunk in indexed],
            "chunk_pages": [i for i, _ in indexed]}, pages


def prepare(manifest, pdf_dir, fetch):
    references = {}
    pages = {}
    for document in manifest["documents"]:
        path = pdf_dir / document["file"]
        if not path.exists() and fetch:
            with httpx.Client(follow_redirects=True, timeout=45) as client:
                response = client.get(document["url"])
                response.raise_for_status()
            if sha(response.content) != document["sha256"]:
                raise ValueError(f"Downloaded PDF revision mismatch for {document['id']}")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(response.content)
        source = path.read_bytes()
        if sha(source) != document["sha256"]:
            raise ValueError(f"PDF revision mismatch for {document['id']}")
        references[document["id"]], pages[document["id"]] = open_pdf(source, document["id"])
    for case in manifest["cases"]:
        if "counterfactual" in case:
            name = "counterfactual-" + case["document"]
            references[name], pages[name] = open_pdf(make_pdf([case["counterfactual"]]), name)
        for gold in case["evidence"]:
            if not contains(pages[gold["document"]][gold["page"] - 1], gold["anchor"]):
                raise ValueError(f"{case['id']}: anchor missing on PDF page {gold['page']}: {gold['anchor']}")
    return references


def groups(manifest):
    cases = manifest["cases"]
    for document in manifest["documents"]:
        regular = [c for c in cases if c["document"] == document["id"] and "counterfactual" not in c]
        if regular:
            yield document["id"], regular, [document["id"]]
        for case in cases:
            if case["document"] == document["id"] and "counterfactual" in case:
                yield case["id"], [case], [document["id"], "counterfactual-" + document["id"]]


class SlowProbeClient(httpx.AsyncClient):
    """Keep live provider timeouts while allowing a CPU-only assessment to finish."""

    async def post(self, url, **kwargs):
        if str(url) == f"{OLLAMA_BASE_URL}/api/generate":
            kwargs["timeout"] = 150
        return await super().post(url, **kwargs)


async def retry_external_assessments(state, checkpoint, jobs):
    slots = asyncio.Semaphore(jobs)

    async def check(row):
        async with slots, SlowProbeClient() as client:
            result = await verify_claim(client, 0, row["gold_claim"])
            return row, result

    pending = [
        check(row) for group in state["groups"] for row in group["rows"]
        if row["external_origin"] == "gold_claim_probe"
        and row["external"] and "could not be assessed" in row["external"]["reason"].lower()
        and "external_first_attempt" not in row
    ]
    for task in asyncio.as_completed(pending):
        row, result = await task
        row["external_first_attempt"] = row["external"]
        row["external"] = result.model_dump()
        row["external_origin"] = "gold_claim_probe_retry"
        atomic_json(checkpoint, state)
        print(f"external retry: {row['id']} -> {result.status}", flush=True)


def anchor_hit(passage, gold, quote=False):
    text = passage.quote if quote else passage.text
    return (passage.document == gold["document"] and passage.page == gold["page"]
            and contains(text, gold["anchor"])
            and (not quote or passage.relationship == gold["relationship"]))


async def run_group(name, cases, documents, external_scope):
    parts = []
    cursor = 0
    for case in cases:
        start = cursor
        cursor += len(case["claim"])
        parts.append((start, cursor))
        cursor += 2
    request = AnalyzeRequest(
        content="\n\n".join(case["claim"] for case in cases), documents=documents,
        verify_external=external_scope == "all",
    )
    try:
        result = await analyze_content(request, analyzer_passages)
        extracted = result.claims
        error = None
    except HTTPException as exc:
        result = None
        extracted = []
        error = {"http_status": exc.status_code, "detail": exc.detail}
    unused = set(range(len(extracted)))
    rows = []
    for case, (start, end) in zip(cases, parts, strict=True):
        expected = {normalized(text) for text in [case["claim"], *case.get("aliases", [])]}
        overlapping = [i for i in sorted(unused) if extracted[i].span.start >= start and extracted[i].span.end <= end]
        matching = next((i for i in overlapping if normalized(extracted[i].text) in expected), None)
        prediction = extracted[matching] if matching is not None else None
        if prediction:
            unused.remove(matching)
        passages = analyzer_passages(case["claim"], request.documents)
        gold = case["evidence"]
        citations = prediction.document_evidence if prediction else []
        external_check = None
        external_origin = None
        if prediction and prediction.external_verification:
            external_check = prediction.external_verification
            external_origin = "analyzer"
        elif external_scope != "none" and "external_expected" in case:
            # The independent probe uses the frozen claim wording.
            async with SlowProbeClient() as client:
                external_check = await verify_claim(client, 0, case["claim"])
            external_origin = "gold_claim_probe"
        rows.append({
            "id": case["id"], "kind": case["kind"], "document": case["document"],
            "gold_claim": case["claim"], "label": case["label"], "gold_evidence": gold,
            "span_candidates": [extracted[i].model_dump() for i in overlapping],
            "matched": prediction is not None, "span_detected": bool(overlapping),
            "pdf_verdict": verdict_for(citations, None)[0] if prediction else "missing",
            "combined_verdict": (prediction.verdict if prediction else "missing") if external_scope == "all" else None,
            "retrieved": [passage.model_dump() for passage in passages],
            "gold_pages_retrieved": sum(any(p.document == e["document"] and p.page == e["page"] for p in passages) for e in gold),
            "gold_anchors_retrieved": sum(any(anchor_hit(p, e) for p in passages) for e in gold),
            "gold_anchors_cited": sum(any(anchor_hit(p, e, quote=True) for p in citations) for e in gold),
            "correct_citations": sum(any(anchor_hit(p, e, quote=True) for e in gold) for p in citations),
            "citation_count": len(citations), "external_expected": case.get("external_expected"),
            "external_origin": external_origin, "external": external_check.model_dump() if external_check else None,
        })
    return {"id": name, "rows": rows, "extra_claims": [extracted[i].model_dump() for i in sorted(unused)],
            "processing_ms": result.processing_ms if result else None, "error": error}


def ratio(a, b):
    return a / b if b else None


def score(rows, extra=0):
    matched = sum(r["matched"] for r in rows)
    evidence_total = sum(len(r["gold_evidence"]) for r in rows)
    citations = sum(r["citation_count"] for r in rows)
    decisive = [r for r in rows if r["label"] in LABELS[:2]]
    scores = {
        "claims": len(rows), "exact_claim_matches": matched, "unmatched_predictions": extra,
        "extraction_precision": ratio(matched, matched + extra),
        "extraction_recall": ratio(matched, len(rows)),
        "extraction_f1": ratio(2 * matched, len(rows) + matched + extra),
        "source_span_detection": ratio(sum(r["span_detected"] for r in rows), len(rows)),
        "retrieval_page_recall": ratio(sum(r["gold_pages_retrieved"] for r in rows), evidence_total),
        "retrieval_anchor_recall": ratio(sum(r["gold_anchors_retrieved"] for r in rows), evidence_total),
        "citation_precision": ratio(sum(r["correct_citations"] for r in rows), citations),
        "citation_recall": ratio(sum(r["gold_anchors_cited"] for r in rows), evidence_total),
        "citations": citations, "gold_evidence_items": evidence_total,
    }
    for mode in ("pdf", "combined"):
        if mode == "combined" and any(r["combined_verdict"] is None for r in rows):
            continue
        key = mode + "_verdict"
        confusion = Counter((r["label"], r[key]) for r in rows)
        classes = {}
        for label in LABELS:
            tp = confusion[label, label]
            predicted = sum(r[key] == label for r in rows)
            gold = sum(r["label"] == label for r in rows)
            classes[label] = ratio(2 * tp, gold + predicted)
        active = [value for value in classes.values() if value is not None]
        scores[mode] = {
            "correct": sum(confusion[label, label] for label in LABELS),
            "accuracy": ratio(sum(confusion[label, label] for label in LABELS), len(rows)),
            "macro_f1": ratio(sum(active), len(active)),
            "matched_only_accuracy": ratio(sum(confusion[label, label] for label in LABELS), matched),
            "false_refusal_rate": ratio(sum(r[key] in {"missing", "insufficient_evidence"} for r in decisive), len(decisive)),
            "per_class_f1": classes,
            "confusion": {label: {p: confusion[label, p] for p in (*LABELS, "missing")} for label in LABELS},
        }
    return scores


def external_scores(rows):
    available = [r for r in rows if r["external"]]
    probes = [r for r in rows if r["external_expected"]]
    errors = [r for r in available if "could not be assessed" in r["external"]["reason"].lower()]
    total_outage = [r for r in available if "both sources were unavailable" in r["external"]["reason"].lower()]
    probe_usable = [r for r in probes if r in available and r not in errors and r not in total_outage]
    return {
        "attempted_claims": len(available), "cited_claims": sum(bool(r["external"]["sources"]) for r in available),
        "provider_mentions_in_citations": dict(Counter(item["provider"] for r in available for item in r["external"]["sources"])),
        "any_outage_or_fallback": sum("unavailable" in r["external"]["reason"].lower() for r in available),
        "total_outages": len(total_outage), "assessment_errors": len(errors),
        "slow_cpu_retries": sum("external_first_attempt" in r for r in available),
        "labeled_probes": len(probes), "usable_probes": len(probe_usable),
        "usable_probe_agreement": ratio(sum(r["external"]["status"] == r["external_expected"] for r in probe_usable), len(probe_usable)),
    }


def atomic_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def write_report(path, report):
    atomic_json(path, report)
    metrics = report["real_pdf"]
    pct = lambda v: f"{v:.1%}" if v is not None else "Unavailable"
    lines = [
        f"# Analyzer benchmark - {report['split']}", "",
        f"{report['model']} - {len(report['documents'])} papers - {metrics['claims']} real-PDF claims",
        "", "| Metric | Result |", "| --- | ---: |",
    ]
    for title, value in [
        ("Extraction F1 (exact normalized)", metrics["extraction_f1"]),
        ("Source span detection", metrics["source_span_detection"]),
        ("Gold page retrieval recall", metrics["retrieval_page_recall"]),
        ("Gold anchor retrieval recall", metrics["retrieval_anchor_recall"]),
        ("PDF classification accuracy", metrics["pdf"]["accuracy"]),
        ("PDF classification Macro-F1", metrics["pdf"]["macro_f1"]),
        ("PDF false refusal rate", metrics["pdf"]["false_refusal_rate"]),
        ("Citation precision", metrics["citation_precision"]),
        ("Citation recall", metrics["citation_recall"]),
    ]:
        lines.append(f"| {title} | {pct(value)} |")
    if "combined" in metrics:
        lines.append(f"| Combined classification accuracy against PDF gold | {pct(metrics['combined']['accuracy'])} |")
    conflicting = report["controlled_conflicts"]
    external = report["external"]
    lines += [
        "", f"Controlled conflicts correctly abstained on {conflicting['pdf']['correct']}/{conflicting['claims']} cases "
        f"and cited both labeled sides in {conflicting['both_sides_cited']} cases.",
        "", f"Live external verification produced {external['attempted_claims']} results, including "
        f"{external['cited_claims']} with citations. There were {external['total_outages']} total outages and "
        f"{external['assessment_errors']} assessment errors. Labeled live probes agreed with expectations "
        f"at {pct(external['usable_probe_agreement'])} over {external['usable_probes']}/{external['labeled_probes']} usable probes.",
        "", "PDF labels were written from pinned source passages before the model run. Exact normalized scoring "
        "can undercount valid model paraphrases. The JSON retains candidate spans for independent adjudication.",
        "", "Controlled conflicts use a separately labeled synthetic counterfactual paired with a real source. "
        "They are excluded from the main real-PDF metrics. Live provider results depend on run time and coverage.",
        "",
    ]
    path.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")


async def run(args, manifest, references, digest):
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=10)
        response.raise_for_status()
        installed = {model["name"]: model["digest"] for model in response.json()["models"]}
    if OLLAMA_MODEL not in installed:
        raise RuntimeError(f"Local model {OLLAMA_MODEL} is missing")
    metadata = {"manifest_sha256": digest, "model": OLLAMA_MODEL, "model_digest": installed[OLLAMA_MODEL],
                "split": args.split, "external_scope": args.external_scope}
    state = {"metadata": metadata, "groups": []}
    path = args.output / f"{args.split}.json"
    checkpoint = args.output / f"{args.split}.checkpoint.json"
    args.output.mkdir(parents=True, exist_ok=True)
    if args.resume and checkpoint.exists():
        state = json.loads(checkpoint.read_text(encoding="utf-8"))
        if state["metadata"] != metadata:
            raise ValueError("Checkpoint settings, manifest, or model differ")
    done = {group["id"] for group in state["groups"] if not group["error"]}
    slots = asyncio.Semaphore(args.jobs)

    async def execute(name, cases, doc_ids):
        async with slots:
            return await run_group(name, cases, [references[doc] for doc in doc_ids], args.external_scope)

    pending = [execute(name, cases, doc_ids) for name, cases, doc_ids in groups(manifest) if name not in done]
    for task in asyncio.as_completed(pending):
        group = await task
        name = group["id"]
        state["groups"] = [item for item in state["groups"] if item["id"] != name] + [group]
        atomic_json(checkpoint, state)
        print(f"{args.split}: {name}, {sum(row['matched'] for row in group['rows'])}/{len(group["rows"])} exact matches"
              + (f", error {group['error']}" if group["error"] else ""), flush=True)
    if args.retry_external:
        await retry_external_assessments(state, checkpoint, args.jobs)
    real = [g for g in state["groups"] if g["rows"][0]["kind"] != "controlled_conflict"]
    conflicts = [g for g in state["groups"] if g["rows"][0]["kind"] == "controlled_conflict"]
    rows = [row for group in real for row in group["rows"]]
    all_rows = [row for group in state["groups"] for row in group["rows"]]
    conflict_rows = [row for group in conflicts for row in group["rows"]]
    controlled = score(conflict_rows, sum(len(group["extra_claims"]) for group in conflicts))
    controlled["both_sides_cited"] = sum(
        row["gold_anchors_cited"] == len(row["gold_evidence"]) for row in conflict_rows
    )
    report = {
        **metadata, "generated_utc": datetime.now(timezone.utc).isoformat(), "documents": manifest["documents"],
        "real_pdf": score(rows, sum(len(g["extra_claims"]) for g in real)),
        "controlled_conflicts": controlled,
        "by_kind": {kind: score([r for r in rows if r["kind"] == kind],
                                sum(len(r["span_candidates"]) - r["matched"] for r in rows if r["kind"] == kind))
                    for kind in sorted({r["kind"] for r in rows})},
        "external": external_scores(all_rows),
        "median_batch_ms": median(times) if (times := [g["processing_ms"] for g in real if g["processing_ms"] is not None]) else None,
        "failed_batches": sum(bool(g["error"]) for g in state["groups"]), "groups": state["groups"],
    }
    write_report(path, report)
    print(f"{args.split}: wrote {path}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("development", "held_out"), required=True)
    parser.add_argument("--pdf-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--fetch", action="store_true", help="Download missing revision-pinned PDFs")
    parser.add_argument("--check-labels", action="store_true", help="Check PDF hashes and anchor pages without running Ollama")
    parser.add_argument("--live-external", action="store_true", help="Run the frozen, independently labeled external probes")
    parser.add_argument("--external-all", action="store_true", help="Additionally enable inline external verification for every extraction")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--retry-external", action="store_true",
                        help="Retry failed gold-claim assessments once with a 150-second model timeout")
    parser.add_argument("--jobs", type=int, choices=(1, 2), default=2, help="Concurrent document batches")
    args = parser.parse_args()
    args.external_scope = "all" if args.external_all else "labeled" if args.live_external else "none"
    raw = (DATA / f"{args.split}.json").read_bytes()
    manifest = json.loads(raw)
    other = "development" if args.split == "held_out" else "held_out"
    other_manifest = json.loads((DATA / f"{other}.json").read_bytes())
    if {d["sha256"] for d in manifest["documents"]} & {d["sha256"] for d in other_manifest["documents"]}:
        parser.error("PDF revision appears in both splits")
    references = prepare(manifest, args.pdf_dir, args.fetch)
    print(f"{args.split}: validated {len(manifest['documents'])} PDF revisions and {len(manifest['cases'])} cases", flush=True)
    if args.check_labels:
        return
    if args.output is None:
        parser.error("--output is required when running evaluation")
    asyncio.run(run(args, manifest, references, sha(raw)))


if __name__ == "__main__":
    main()
