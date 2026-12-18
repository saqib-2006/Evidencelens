"""CPU semantic verification ablation on explicitly labeled source paragraphs."""
import argparse
import asyncio
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from statistics import median
from time import perf_counter

import httpx
from fastapi import HTTPException
import numpy as np
import onnxruntime as ort
import psutil
from tokenizers import Tokenizer

from analyzer import (EXTRACTION_PROMPT, Extraction, Passage, assess_document_sources,
                      explicit_relation_evidence, structured, validated_extraction, verdict_for)
from analyzer_relations import quantitative_relation
from main import RetrievalRequest, retrieve

LABELS = ("supported", "contradicted", "insufficient_evidence")
NLI_LABELS = {"entailment": LABELS[0], "contradiction": LABELS[1], "neutral": LABELS[2]}
MANIFEST = Path(__file__).with_name("semantic_verification_cases.tsv")


class Encoder:
    def __init__(self, directory, features=False):
        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=384)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("[PAD]") or 0)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(str(directory / "model_quint8_avx2.onnx"),
                                            sess_options=options, providers=["CPUExecutionProvider"])
        self.features = features
        if not features:
            config = json.loads((directory / "config.json").read_text())
            self.labels = [NLI_LABELS[value] for _, value in sorted(config["id2label"].items(), key=lambda x:int(x[0]))]

    def infer(self, values):
        encoded = self.tokenizer.encode_batch(values)
        arrays = {
            name: np.asarray([getattr(item, attr) for item in encoded], dtype=np.int64)
            for name, attr in (("input_ids", "ids"), ("attention_mask", "attention_mask"),
                               ("token_type_ids", "type_ids"))
        }
        feed = {item.name: arrays[item.name] for item in self.session.get_inputs()}
        values = self.session.run(None, feed)[0]
        if self.features:
            mask = arrays["attention_mask"][:, :, None]
            vectors = (values * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1)
            return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12)
        probabilities = np.exp(values - values.max(axis=1, keepdims=True))
        return probabilities / probabilities.sum(axis=1, keepdims=True)

    def classify(self, claim, passages):
        return [dict(zip(self.labels, map(float, row), strict=True))
                for row in self.infer([(p.text, claim) for p in passages])]


def load_cases(root, split):
    rows = []
    for number, line in enumerate(MANIFEST.read_text(encoding="utf-8-sig").splitlines(), 1):
        section, doc, label, claim, anchor = line.lstrip("\ufeff").split("|")
        if split == section:
            rows.append((str(number), doc, label, claim, anchor))
    documents = {}
    for doc in {row[1] for row in rows}:
        raw = (root / f"rfc{doc}.txt").read_text(encoding="utf-8-sig")
        documents[doc] = [" ".join(para.split()) for para in re.split(r"\n\s*\n", raw) if para.strip()]
    return rows, documents


def verdict(scores, cutoff=0):
    labels = {max(row, key=row.get) for row in scores if max(row.values()) >= cutoff} - {LABELS[2]}
    return next(iter(labels)) if len(labels) == 1 else LABELS[2]


def metrics(rows):
    confusion = {gold: {label: 0 for label in (*LABELS,"error")} for gold in LABELS}
    for gold, pred, _ in rows:
        confusion[gold][pred] += 1
    def divide(a,b):
        return a/b if b else None
    f1 = [divide(2*confusion[k][k],sum(confusion[k].values())+sum(row[k] for row in confusion.values())) for k in LABELS]
    valid = [x for x in f1 if x is not None]
    return {
        "accuracy": divide(sum(confusion[k][k] for k in LABELS),len(rows)),
        "macro_f1": divide(sum(valid),len(valid)),
        "contradiction_recall": divide(confusion[LABELS[1]][LABELS[1]],sum(confusion[LABELS[1]].values())),
        "false_support_rate": divide(sum(confusion[k][LABELS[0]] for k in LABELS[1:]),
                                      sum(sum(confusion[k].values()) for k in LABELS[1:])),
        "false_refusal_rate": divide(sum(confusion[k][LABELS[2]]+confusion[k]["error"] for k in LABELS[:2]),
                                      sum(sum(confusion[k].values()) for k in LABELS[:2])),
        "median_ms": median(t for _,_,t in rows)*1000,
        "confusion": confusion,
    }


async def run(args):
    process = psutil.Process()
    result = {"split": args.split, "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
              "resource": {"before_load_mib": process.memory_info().rss / 2**20}}
    nli = Encoder(args.root / "model")
    result["resource"]["nli_loaded_mib"] = process.memory_info().rss / 2**20
    dense = Encoder(args.root / "embedding", features=True)
    cases, docs = load_cases(args.root, args.split)
    vectors = {doc: np.vstack([dense.infer(parts[i:i+24]) for i in range(0,len(parts),24)])
               for doc, parts in docs.items()}
    stats = Counter()
    rows = []
    scores = {}
    citation_stats = {}
    async with httpx.AsyncClient() as client:
        for key, doc, expected, claim, anchor in cases:
            texts = docs[doc]
            gold = [i for i,t in enumerate(texts) if anchor.casefold() in t.casefold()]
            if not gold:
                raise ValueError(f"Missing source anchor for case {key}")
            hits = retrieve(RetrievalRequest(question=claim,chunks=texts,chunk_pages=[1]*len(texts),limit=8))
            lexical = [hit.chunk_index for hit in hits]
            similarity = np.argsort(-(vectors[doc] @ dense.infer([claim])[0])).tolist()
            pool = list(dict.fromkeys(lexical[:8]+similarity[:8]))
            rank = sorted(pool,key=lambda i: sum(1/(10+ranking.index(i)) for ranking in (lexical,similarity[:8]) if i in ranking),reverse=True)
            def passages(indices):
                return [Passage(document_index=0,document=doc,page=1,text=texts[i][:950]) for i in indices]
            rerank_values = nli.classify(claim,passages(rank))
            rerank = sorted(range(len(rank)),key=lambda i: (1-rerank_values[i][LABELS[2]])+0.15/(i+1),reverse=True)
            best = [rank[i] for i in rerank[:4]]
            context = list(dict.fromkeys(j for i in rank[:4] for j in (i,i-1,i+1) if 0<=j<len(texts)))
            for name, found in (("lexical",lexical[:4]),("semantic",similarity[:4]),("hybrid",rank[:4]),
                                ("nli_rerank",best),("context_expanded_at_most_12",context)):
                stats[name] += bool(set(found)&set(gold))
            example={"id":key,"document":doc,"claim":claim,"label":expected,"gold_indices":gold,
                     "gold_passages":[texts[i] for i in gold],"automatic_indices":lexical[:4],"predictions":{}}
            for source, evidence in (("verified",passages(gold[:1])),("retrieved",passages(lexical[:4]))):
                t=perf_counter()
                probabilities = nli.classify(claim,evidence)
                nli_time=perf_counter()-t
                rule_start=perf_counter()
                relation=quantitative_relation(claim)
                decision=verdict_for(explicit_relation_evidence(relation,evidence) if relation else [],None)[0]
                rules_time=perf_counter()-rule_start
                hybrid_values={
                    "nli": (verdict(probabilities),nli_time),
                    "rules": (decision,rules_time),
                    "hybrid": (decision if decision!=LABELS[2] else verdict(probabilities,0.85),nli_time+rules_time),
                }
                selected = {
                    "nli": [(item.text, max(probs, key=probs.get)) for item, probs in zip(evidence, probabilities, strict=True)
                            if max(probs, key=probs.get) != LABELS[2]],
                    "rules": [],
                    "hybrid": [],
                }
                if relation:
                    selected["rules"] = [(cite.quote,cite.relationship) for cite in explicit_relation_evidence(relation,evidence)]
                selected["hybrid"] = (selected["rules"] if decision != LABELS[2] else [
                    (item.text, max(probs, key=probs.get)) for item, probs in zip(evidence, probabilities, strict=True)
                    if max(probs.values()) >= 0.85 and max(probs, key=probs.get) != LABELS[2]
                ])
                if not args.skip_ollama:
                    ollama_start=perf_counter()
                    try:
                        citations=await assess_document_sources(client,claim,evidence,bool(re.search(r"\d",claim)))
                        prediction=verdict_for(citations,None)[0]
                    except HTTPException as error:
                        citations=[]
                        prediction="error"
                        example.setdefault("errors", {})[source]=str(error.detail)
                    hybrid_values["ollama"]=(prediction,perf_counter()-ollama_start)
                    selected["ollama"] = [(cite.quote, cite.relationship) for cite in citations]
                for name,(prediction, elapsed) in hybrid_values.items():
                    metric=source+"_"+name
                    scores.setdefault(metric,[]).append((expected,prediction,elapsed))
                    example["predictions"][metric]=prediction
                    accepted = selected[name]
                    matching = sum(relation_label == expected and anchor.casefold() in quote.casefold()
                                   for quote, relation_label in accepted)
                    counts = citation_stats.setdefault(metric, Counter())
                    counts.update(citations=len(accepted), correct_citations=matching,
                                  decisive=int(expected != LABELS[2]), recalled=int(bool(matching)))
                    example.setdefault("citations", {})[metric] = accepted
            print(key,expected,example["predictions"],flush=True)
            rows.append(example)
        if not args.skip_ollama:
            content="\n\n".join(case[3] for case in cases)
            extraction_start=perf_counter()
            try:
                extracted=await structured(client,Extraction,EXTRACTION_PROMPT,{"content":content})
                extracted,_=validated_extraction(content,extracted)
                def canonical(text):
                    return tuple(re.findall(r"[^\W_]+",text.casefold()))
                gold={canonical(case[3]) for case in cases}
                predicted={canonical(text) for text,_ in extracted}
                result["extraction"]={"exact_f1":2*len(predicted&gold)/(len(predicted)+len(gold)),
                                      "matches":len(predicted&gold),"predictions":len(predicted),"gold":len(gold),
                                      "ms":(perf_counter()-extraction_start)*1000}
            except HTTPException as error:
                result["extraction"]={"error":str(error.detail)}
    memory=process.memory_info()
    result["resource"].update({"final_rss_mib":memory.rss/2**20,"peak_working_set_mib":getattr(memory,"peak_wset",memory.rss)/2**20})
    result["retrieval_hits"]={key:stats[key] for key in ("lexical","semantic","hybrid","nli_rerank","context_expanded_at_most_12")}
    result["metrics"]={name:metrics(values) for name,values in scores.items()}
    result["citation_counts"] = citation_stats
    result["cases"]=rows
    args.output.write_text(json.dumps(result,indent=2),encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--split",choices=("development","evaluation"),required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--skip-ollama",action="store_true")
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
