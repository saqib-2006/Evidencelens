from pathlib import Path
import httpx
exec(compile(Path(__file__).with_name("benchmark.py").read_text(encoding="utf-8-sig").split('out=root/"outputs/minilm-rerank"')[0],"<shared benchmark>","exec"))
from hybrid_retrieval import embed,MODEL
manifest=json.loads((repo/"analyzer_benchmark/development.json").read_text())
document=manifest["documents"][0]
subset=dict(documents=[document],cases=[c for c in manifest["cases"] if c["document"]==document["id"] and "counterfactual" not in c])
doc=prepare(subset,root/"work/benchmark_pdfs",False)[document["id"]]
chunks=doc["chunks"]
results=[]
with httpx.Client(timeout=45,trust_env=False) as client:
 for name,encode in [("archived quantized ONNX",dense.infer),(MODEL,lambda words:embed(client,list(words)))]:
    start=time.perf_counter()
    matrix=np.concatenate([encode(chunks[i:i+32]) for i in range(0,len(chunks),32)])
    index_ms=round((time.perf_counter()-start)*1000)
    matrix=matrix/np.maximum(np.linalg.norm(matrix,axis=1,keepdims=True),1e-12)
    rows=[]
    for c in subset["cases"]:
        start=time.perf_counter();v=np.asarray(encode([c["claim"]]))[0]
        distance=matrix@(v/max(np.linalg.norm(v),1e-12))
        ranks=np.argsort(-distance,kind="stable")[:4].tolist()
        hits=[i for i in ranks if any(anchor_hit(Passage(document_index=0,document=document["id"],page=doc["chunk_pages"][i],text=chunks[i]),a) for a in c["evidence"])]
        rows.append(dict(id=c["id"],decisive=bool(c["evidence"]),hits=hits,ms=round((time.perf_counter()-start)*1000)))
    results.append(dict(model=name,dimensions=matrix.shape[1],chunks=len(chunks),index_ms=index_ms,rows=rows))
(root/"outputs/minilm-rerank/embedding_dev_compare.json").write_text(json.dumps(results,indent=2))
