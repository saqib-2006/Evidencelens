import re
from pathlib import Path
exec(compile(Path(__file__).with_name("benchmark.py").read_text(encoding="utf-8-sig").split('out=root/"outputs/minilm-rerank"')[0],"<shared benchmark>","exec"))
from main import chunk_text
out=root/"outputs/minilm-rerank"
ranker=json.loads((out/"development_extended.json").read_text())["selected"]
body=(out/"rfc8259.txt").read_text()
headers=list(re.finditer(r"^([0-9]+(?:\.[0-9]+)*)\.?  \S[^\n]*$",body,re.M))
chunks=[];sections=[]
for i,head in enumerate(headers):
    section=head[1]
    if section.split(".")[0] not in {str(n) for n in range(1,14)}:continue
    for chunk in chunk_text(body[head.start():headers[i+1].start() if i+1<len(headers) else len(body)]):
        chunks.append(chunk);sections.append(section)
assert {"2","4","5","6","8.1","9","11"}<=set(sections)
matrix=np.concatenate([dense.infer(chunks[i:i+32]) for i in range(0,len(chunks),32)])
data=[json.loads(line) for line in (repo/"documentation/hybrid_rag_optimization/SEMANTIC_CHALLENGE_DATASET.jsonl").read_text(encoding="utf-8-sig").splitlines()]
for row in data:
    q=row["question"]
    lex=[h.chunk_index for h in retrieve(RetrievalRequest(question=q,chunks=chunks,chunk_pages=[1]*len(chunks),limit=8))]
    vec=np.argsort(-(matrix @ dense.infer([q])[0]),kind="stable")[:8].tolist()
    pool=fuse(lex,vec)[:8]
    if ranker.startswith("weighted"):
        weight=int(ranker.split("-")[-1])
        left={i:weight/(60+k) for k,i in enumerate(lex,1)}
        right={i:1/(60+k) for k,i in enumerate(vec,1)}
        ordered=sorted(left.keys()|right.keys(),key=lambda i:(-left.get(i,0)-right.get(i,0),i))
    elif ranker=="lexical-reranked":
        ordered=rerank(q,chunks,lex) if lex else []
    else:
        ordered=rerank(q,chunks,pool)
        if ranker.startswith("preserve"):
            ordered=list(dict.fromkeys(lex[:int(ranker.split("-")[-1])]+ordered))
    row.update(lexical_sections=[sections[i] for i in lex[:4]],selected_sections=[sections[i] for i in ordered[:4]])
(out/"challenge.json").write_text(json.dumps(dict(selected=ranker,rows=data),indent=2))
