"""Use the development-selected ranker with the actual Analyzer evaluator."""
import json,sys
from functools import lru_cache
from pathlib import Path
# Load the exact experiment functions without starting its offline harness.
code=Path(__file__).with_name("benchmark.py").read_text(encoding="utf-8-sig")
exec(compile(code.split('out=root/"outputs/minilm-rerank"')[0],"<shared benchmark>","exec"))
import main as appcode
import evaluate_analyzer_real as evaluation

@lru_cache(maxsize=4)
def matrix_for(chunks):
    return np.concatenate([dense.infer(list(chunks[i:i+32])) for i in range(0,len(chunks),32)])

ranker=json.loads((root/"outputs/minilm-rerank/development_extended.json").read_text())["selected"]
def ranks(request):
    chunks=request.chunks
    if not chunks:return [],ranker
    lexical=[p.chunk_index for p in retrieve(request.model_copy(update={"limit":8}))]
    vector=np.argsort(-(matrix_for(tuple(chunks)) @ dense.infer([request.question])[0]),kind="stable")[:8].tolist()
    pool=fuse(lexical,vector)[:8]
    if ranker.startswith("weighted"):
        weight=int(ranker.split("-")[-1])
        left={i:weight/(60+k) for k,i in enumerate(lexical,1)}
        right={i:1/(60+k) for k,i in enumerate(vector,1)}
        ranked=sorted(left.keys()|right.keys(),key=lambda i:(-left.get(i,0)-right.get(i,0),i))
    elif ranker=="lexical-reranked":
        ranked=rerank(request.question,chunks,lexical) if lexical else []
    else:
        ranked=rerank(request.question,chunks,pool)
        if ranker.startswith("preserve"):
            keep=int(ranker.split("-")[-1])
            ranked=list(dict.fromkeys(lexical[:keep]+ranked))
    return [appcode.EvidencePassage(chunk_index=i,page=request.chunk_pages[i],text=chunks[i]) for i in ranked[:request.limit]],ranker

appcode.ranked_retrieval=ranks
sys.argv=[sys.argv[0],"--split","held_out","--pdf-dir",str(root/"work/benchmark_pdfs"),
          "--output",str(root/"outputs/minilm-rerank/live_analyzer"),"--jobs","1","--resume"]
evaluation.main()
