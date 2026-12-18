import hashlib,json,sys,time,statistics
from pathlib import Path
import numpy as np, onnxruntime as ort, psutil
from tokenizers import Tokenizer

root=Path.cwd()
repo=Path(sys.argv[1]);sys.path.insert(0,str(repo))
from analyzer import Passage
from evaluate_analyzer_real import prepare,anchor_hit
from evaluate_semantics import Encoder
from hybrid_retrieval import fuse
from main import retrieve,RetrievalRequest

lab=root/"work/semantic-lab"
model=root/"work/ms-marco-minilm"
tokenizer=Tokenizer.from_file(str(model/"tokenizer.json"))
tokenizer.enable_truncation(max_length=384)
tokenizer.enable_padding(pad_id=0)
options=ort.SessionOptions()
options.intra_op_num_threads=4
options.inter_op_num_threads=1
session=ort.InferenceSession(str(model/"model.onnx"),sess_options=options,providers=["CPUExecutionProvider"])
dense=Encoder(lab/"embedding",features=True)

def rerank(q,chunks,indices):
    pairs=tokenizer.encode_batch([(q,chunks[i]) for i in indices])
    keys={"input_ids":"ids","attention_mask":"attention_mask","token_type_ids":"type_ids"}
    feed={item.name:np.asarray([getattr(p,keys[item.name]) for p in pairs],dtype=np.int64) for item in session.get_inputs()}
    logits=session.run(None,feed)[0].reshape(-1)
    return sorted(indices,key=lambda i:-float(logits[indices.index(i)]))

def metrics(rows):
    decisive=[r for r in rows if r["anchors"]]
    hits=sum(bool(r["first"]) for r in decisive)
    return dict(cases=len(rows),decisive=len(decisive),hit=hits/len(decisive),
      mrr=sum(1/r["first"] for r in decisive if r["first"])/len(decisive),
      precision=sum(r["correct"] for r in decisive)/sum(len(r["ranked"]) for r in decisive),
      recall=sum(r["correct"] for r in decisive)/sum(r["positives"] for r in decisive),
      median_ms=statistics.median(r["ms"] for r in rows))

def run(split,configs):
    path=repo/"analyzer_benchmark"/(split+".json")
    manifest=json.loads(path.read_text())
    refs=prepare(manifest,root/"work/benchmark_pdfs",False)
    results={key:[] for key in configs}
    for d in manifest["documents"]:
        name=d["id"]; doc=refs[name]; chunks=doc["chunks"]; pages=doc["chunk_pages"]
        matrix=np.concatenate([dense.infer(chunks[i:i+32]) for i in range(0,len(chunks),32)])
        for case in manifest["cases"]:
            if case["document"]!=name or "counterfactual" in case:continue
            q=case["claim"]
            start=time.perf_counter()
            lex=[x.chunk_index for x in retrieve(RetrievalRequest(question=q,chunks=chunks,chunk_pages=pages,limit=20))]
            lex_ms=(time.perf_counter()-start)*1000
            start=time.perf_counter()
            cosine=matrix@dense.infer([q])[0]
            vec=np.argsort(-cosine,kind="stable").tolist()[:20]
            dense_ms=(time.perf_counter()-start)*1000
            anchor=case["evidence"]
            relevant={i for i,(chunk,page) in enumerate(zip(chunks,pages)) if any(anchor_hit(Passage(document_index=0,document=name,page=page,text=chunk),e) for e in anchor)}
            for config in configs:
                start=time.perf_counter()
                if config=="lexical":ids=lex[:4]
                elif config=="vector":ids=vec[:4]
                elif config=="hybrid":ids=fuse(lex[:4],vec[:4])[:4]
                elif config.startswith("weighted-"):
                    weight=int(config.rsplit("-",1)[1])
                    left={i:weight/(60+k) for k,i in enumerate(lex[:8],1)}
                    right={i:1/(60+k) for k,i in enumerate(vec[:8],1)}
                    ids=sorted(left.keys()|right.keys(),key=lambda i:(-left.get(i,0)-right.get(i,0),i))[:4]
                elif config=="lexical-reranked":
                    ids=rerank(q,chunks,lex[:8])[:4] if lex else []
                elif config.startswith("preserve-"):
                    n=int(config.rsplit("-",1)[1])
                    pool=fuse(lex[:8],vec[:8])[:8]
                    order=rerank(q,chunks,pool)
                    ids=list(dict.fromkeys(lex[:n]+order))[:4]
                else:
                    k=int(config.split("-")[1])
                    ids=fuse(lex[:k],vec[:k])[:k]
                    ids=rerank(q,chunks,ids)[:4]
                elapsed=(time.perf_counter()-start)*1000+lex_ms+(dense_ms if config!="lexical" else 0)
                results[config].append(dict(id=case["id"],ranked=ids,anchors=len(anchor),positives=len(relevant),correct=len(set(ids)&relevant),first=next((i for i,p in enumerate(ids,1) if p in relevant),None),ms=elapsed,lexical=lex[:8],dense=vec[:8],gold_chunks=sorted(relevant),gold=anchor,question=q,cosine=[float(cosine[i]) for i in vec[:8]]))
        print(split,name,flush=True)
    return dict(manifest_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),metrics={c:metrics(rows) for c,rows in results.items()},cases=results)

out=root/"outputs/minilm-rerank"
grid=["weighted-2","weighted-4","preserve-1","preserve-2","rerank-8","lexical-reranked"]
dev=run("development",["lexical","vector","hybrid",*grid])
selected=max(grid,key=lambda c:(dev["metrics"][c]["hit"],dev["metrics"][c]["mrr"],-dev["metrics"][c]["median_ms"]))
(out/"development_extended.json").write_text(json.dumps(dict(selected=selected,**dev),indent=2))
frozen=run("held_out",list(dict.fromkeys(["lexical","vector","hybrid","rerank-8","lexical-reranked",selected])))
(out/"frozen_extended.json").write_text(json.dumps(dict(selected=selected,peak_working_set_mib=psutil.Process().memory_info().peak_wset/1048576,**frozen),indent=2))
print(selected,frozen["metrics"])
