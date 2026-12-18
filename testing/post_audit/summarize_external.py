"""Score final answers against the original answer keys and their own citations."""
import json,re,statistics,sys,unicodedata
from pathlib import Path
root=Path(sys.argv[1])
def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()]
def norm(text):
    text="".join(c for c in unicodedata.normalize("NFKD",text.casefold()) if not unicodedata.combining(c))
    return " "+" ".join(re.findall(r"[^\W_]+",text))+" "
aliases={
 "Neil Armstrong":["Neil Alden Armstrong"], "October 7, 2025":["7 October 2025","2025-10-07"],
 "8,611 metres":["8611 metres","8611 meters","8,611 meters","8611 m","8,611 m"],
 "about 225 Earth days":["225 days","224.7 days","224.7 Earth days","224.701 days","224.701 Earth days"],
 "L. L. Zamenhof":["Ludwik Lejzer Zamenhof","Ludwik Zamenhof","Lazarus Zamenhof"],
}
dataset=Path("testing/e2e_audit/evidence")
gold=[*read(dataset/"browser-questions.jsonl"),*read(dataset/"zero-hit-browser.jsonl"),*read(Path("testing/post_audit/unseen-questions.jsonl"))]
actual={r["id"]:r for r in read(root/"external-live.jsonl")}
rows=[]
for case in gold:
    if case["id"] in {"doc","disabled","mixed","unseen-author"}:
        continue
    row=actual.get(case["id"],{})
    answer=row.get("result",{})
    refs=[s for c in answer.get("external_verification") or [] for s in c["sources"] if s["relationship"]=="supported"]
    keys=[norm(x) for x in [case["expected"],*aliases.get(case["expected"],[])]]
    cited=sum(any(k in norm(s["excerpt"]) for k in keys) for s in refs)
    ok=bool(answer.get("status")=="answered" and cited and not answer.get("citations")
            and any(k in norm(answer.get("answer","")) for k in keys))
    rows.append(dict(id=case["id"],expected=case["expected"],completed=bool(row),status=answer.get("status"),
                     correct=ok,source_count=len(refs),matching_sources=cited,ms=row.get("ms")))
def group(values):
    samples=[v for v in values if v["completed"]]
    return dict(planned=len(values),completed=len(samples),correct=sum(v["correct"] for v in samples),
                matching_sources=sum(v["matching_sources"] for v in samples),sources=sum(v["source_count"] for v in samples),
                refusals=sum(v["status"]=="insufficient_evidence" for v in samples),
                median_ms=statistics.median([v["ms"] for v in samples]) if samples else None)
report=dict(original=group([r for r in rows if not r["id"].startswith("unseen-")]),
            unseen=group([r for r in rows if r["id"].startswith("unseen-")]),rows=rows)
(root/"external-scored.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
print({k:v for k,v in report.items() if k!="rows"})
