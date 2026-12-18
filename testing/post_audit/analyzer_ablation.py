import asyncio,json,sys,time
from pathlib import Path
from unittest.mock import patch
import httpx
sys.path.insert(0,str(Path.cwd()))
import analyzer as a
from main import analyzer_passages
from evidence_checks import quantities
from evaluate_analyzer_real import prepare,anchor_hit

async def run():
    manifest=json.loads(Path("analyzer_benchmark/development.json").read_text())
    refs=prepare(manifest,Path(sys.argv[1]),False)
    path=Path(sys.argv[2])/"analyzer-dev-ablation.jsonl"
    chosen={"1706.03762-01","1706.03762-04","1810.04805-03","1810.04805-05","2010.11929-02","2010.11929-06"}
    original=a.structured
    async with httpx.AsyncClient() as client:
        for c in manifest["cases"]:
            if c["id"] not in chosen:continue
            claim=c["claim"]
            document=a.ReferenceDocument.model_validate(refs[c["document"]])
            passages=analyzer_passages(claim,[document])
            records=[]
            async def trace(client,schema,system,data):
                result=await original(client,schema,system,data)
                records.append({"schema":schema.__name__,"output":result.model_dump()})
                return result
            start=time.perf_counter()
            numeric=next(quantities(claim),None) is not None
            candidates=a.indexed_candidates(claim,passages)
            for strategy in ("quote","indexed"):
                records.clear()
                try:
                    with patch.object(a,"structured",trace):
                        result=await (a.assess_document_sources(client,claim,passages,numeric) if strategy=="quote"
                                      else a.assess_indexed_evidence(client,claim,candidates,numeric=numeric))
                    verdict=a.verdict_for(result,None)[0]
                    cited=sum(any(anchor_hit(citation,e,quote=True) for citation in result) for e in c["evidence"])
                    row=dict(id=c["id"],claim=claim,expected=c["label"],strategy=strategy,verdict=verdict,gold_cited=cited,
                             gold_retrieved=sum(any(anchor_hit(p,e) for p in passages) for e in c["evidence"]),
                             traces=list(records),citations=[p.model_dump() for p in result],ms=round((time.perf_counter()-start)*1000))
                except Exception as exc:
                    row=dict(id=c["id"],strategy=strategy,error=type(exc).__name__,detail=str(exc))
                with path.open("a",encoding="utf-8") as file:file.write(json.dumps(row)+"\n")
                print(row["id"],strategy,row.get("verdict",row.get("error")),flush=True)
                start=time.perf_counter()
asyncio.run(run())
