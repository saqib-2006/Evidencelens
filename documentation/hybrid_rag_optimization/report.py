import csv,json,statistics,sys,shutil
from pathlib import Path
repo=Path(sys.argv[1]); output=Path(__file__).resolve().parent
dest=repo/"documentation/hybrid_rag_optimization"
def load(name,default=None):
    p=output/name
    return json.loads(p.read_text(encoding="utf-8-sig")) if p.is_file() else default
d=load("development_extended.json");f=load("frozen_extended.json");weighted=load("frozen_weighted.json",{})
selected=d["selected"]; live=load("live-qdrant.json",{}); challenge=load("challenge.json",{}).get("rows",[])
def write(name,text):
    (dest/(name+".md")).write_text(text+"\n",encoding="utf-8")
metrics=lambda x:x.get("metrics",{})
cols=["hit","recall","precision","mrr","median_ms"]
def table(mm):
    return "| Variant | Hit@4 | Recall@4 | Precision@4 | MRR@4 | Median ms |\n|---|---:|---:|---:|---:|---:|\n"+"\n".join("| "+k+" | "+" | ".join(f"{v[x]:.3f}" for x in cols)+" |" for k,v in mm.items())
frozen={**metrics(f),**metrics(weighted)}
with (dest/"metrics.csv").open("w",newline="",encoding="utf-8") as out:
    w=csv.writer(out);w.writerow(["split","variant","cases","decisive",*cols])
    for split,rows in [("development",metrics(d)),("frozen",frozen)]:
        for k,v in rows.items():w.writerow([split,k,v["cases"],v["decisive"],*[v[c] for c in cols]])
def rrf(row):
    left={i:1/(60+k) for k,i in enumerate(row["lexical"][:4],1)}
    right={i:1/(60+k) for k,i in enumerate(row["dense"][:4],1)}
    return [(i,round(left.get(i,0)+right.get(i,0),6)) for i in row["ranked"]]
misses=[r for r in f["cases"]["hybrid"] if r["anchors"] and not r["first"]]
write("ROOT_CAUSE_ANALYSIS","# Root cause analysis\n\nBoth frozen misses had their exact anchors in lexical position 3, outside dense top 4. RRF promoted overlapping or higher-ranked single-channel candidates. This is an observed candidate-cutoff and fusion failure. Semantic relevance is not a table-row or exact-entity guarantee.\n\n"+"\n\n".join(
 f"## {r['id']}\n\n{r['question']}\n\nGold: {r['gold']}; chunk IDs {r['gold_chunks']}. Lexical: {r['lexical']}. Dense: {r['dense']}; aligned cosine {list(map(lambda x:round(x,4),r['cosine']))}. Hybrid ordinal/RRF: {rrf(r)}. The top-four ranks displaced the labeled chunk. Lawful alternate excerpts can be relevant even without the exact frozen anchor." for r in misses))
write("RERANKER_EVALUATION",f"""# Reranker evaluation

Used the pinned Apache-2.0 [MS MARCO MiniLM-L6-v2 AVX2 ONNX checkpoint](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2/tree/233902d25c440f23af6f7d6e94d2946bac0bee0a/onnx) with four CPU threads and pair inputs bounded to 384 tokens. The first development sweep chose 8 over 12 or 20 candidates. The extended selector maximized development hit@4, then MRR, then lower latency, and selected **{selected}**. This protects the first lexical hit while reranking the remaining union. Parameters were fixed before the respective frozen reruns.

{table(metrics(d))}

Scores order relevance and cannot establish entailment.""")
write("COMPARATIVE_BENCHMARK",f"""# Frozen benchmark

Same 24 claims, four PDFs and 20 decisive cases. Manifest SHA-256: {f['manifest_sha256']}. Gold-anchor chunk matching uses the labeled page and exact normalized anchor. Precision and recall are micro-averages across decisive cases. Query latencies include ONNX embedding, exact search and reranking where applicable, under concurrent workloads. Peak benchmark process working set: {f['peak_working_set_mib']:.1f} MiB. This table does not measure citations emitted by the Analyzer.

{table(frozen)}

Section-level independent RFC 8259 challenge hits: lexical {sum(r['section'] in r['lexical_sections'] for r in challenge if r['section'])}/11, selected {sum(r['section'] in r['selected_sections'] for r in challenge if r['section'])}/11. The twelfth case has no expected evidence. Section hits are coarser than PDF anchor matching.
""")
models=load("embedding_dev_compare.json",[])
write("EMBEDDING_MODEL_COMPARISON","# Embedding models\n\nRuntime uses the installed Ollama all-minilm:l6-v2. Offline uses the separately pinned MiniLM ONNX encoder with attention-mask mean pooling and normalization. Different runtime artifacts and numerical paths make the measurements distinct even though dimensions agree. The runtime accepts an optional query prefix; this run used none. Both used the same 500-character chunks with 100-character overlap. The following small comparison is one fixed development paper, without model tuning.\n\n"+"\n".join(f"- {m['model']}: {m['dimensions']} dimensions, {m['chunks']} chunks, {m['index_ms']} ms for embedding batches, median {statistics.median(r['ms'] for r in m['rows']):.1f} ms embed plus cosine query, {sum(bool(r['hits']) for r in m['rows'])}/5 decisive hits." for m in models)+"\n\nBGE and Nomic were not evaluated. Native service peak RSS and cold-load distributions were not measured.")
write("LIVE_QDRANT_VALIDATION","# Native Qdrant server validation\n\nUsed the [official Windows release](https://github.com/qdrant/qdrant/releases/tag/v1.20.4) bound to loopback. Docker and WSL were unavailable. Test used a temporary SQLite library and storage path, with the configured live Ollama embeddings.\n\n"+ "\n".join(f"- {k}: {v}" for k,v in live.items())+"\n\nThe first cold upload exceeded the original 12-second timeout and left SQLite available. The warmed rerun succeeded. The code now permits a configurable embedding read timeout (45 seconds default), with a short connection timeout. Production Docker startup and large-library load remain unverified.")
write("RETRIEVAL_OPTIMIZATION","# Retrieval optimization\n\nPreserving the first exact lexical candidate improved the measured MiniLM variant slightly over unconstrained reranking. No reranker is enabled in production. The offline variant uses exact cosine; the real Qdrant test instead exercises the existing filtered retrieval pipeline with Ollama embeddings. The only runtime change here separates embedding timeout from Qdrant HTTP timeout. No frozen label or SQLite schema changed.")
checkpoint=load("live_analyzer/held_out.json")
if checkpoint:
    v=checkpoint["real_pdf"]
    conclusion=f"Live Qwen3:4B with the selected offline candidate ranker: {v['pdf']['correct']}/{v['claims']} correct, Macro-F1 {v['pdf']['macro_f1']:.1%}, citation precision {v['citation_precision']:.1%}, recall {v['citation_recall']:.1%}, false refusal {v['pdf']['false_refusal_rate']:.1%}. This run routes the experiment ranker into the real Analyzer and is separate from the native Qdrant test."
else:
    conclusion="Live frozen Analyzer evaluation has no complete results in this snapshot. Candidate hit rate cannot substitute for emitted citation quality."
write("END_TO_END_RESULTS","# Application evaluation\n\n"+conclusion+"\n\nThe previous lexical application baseline was 12/24 accuracy, 50.5% macro-F1, 34.3% precision and 40% recall. Native Qdrant validated authenticated API retrieval, persistence and fallback, not browser rendering or exhaustive inference load.")
extern=load("external-scored.json",{})
path=output/"external-live.jsonl"
n=len(path.read_text().splitlines()) if path.exists() else 0
write("EXTERNAL_CITATION_REGRESSION",f"# Live external regression\n\n{n} API response records across original cases and supplemental controls; see external-live.jsonl. Strict original-set scoring: {extern.get('original','not yet summarized')}. External evaluation uses the production lexical default, not the offline MiniLM prototype. PDF and external citations are recorded separately. A reachable source URL and an answer-key match do not constitute independent verification of every claim. Browser automation was not repeated here.")
write("FINAL_RECOMMENDATION","# Release recommendation\n\nKeep lexical as the default. The selected reranker restored hit rate against standard RRF and improved the small independent section-hit check, yet frozen recall, precision and MRR still trailed lexical and per-query latency increased. Native Qdrant core checks passed. Production promotion requires ranking and citation improvement plus the remaining browser, resource and release checks.")
for name in ["benchmark.py","benchmark_extended.py","weighted.py","challenge.py","analyzer_live.py","embedding_compare.py","live_qdrant.py","frozen_extended.json","development_extended.json","frozen_weighted.json","embedding_dev_compare.json","challenge.json","live-qdrant.json","external-live.jsonl","external-scored.json","live_analyzer/held_out.json"]:
    src=output/name
    if src.is_file():shutil.copyfile(src,dest/("analyzer-frozen.json" if "/" in name else name))
