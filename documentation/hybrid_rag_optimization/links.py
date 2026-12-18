"""Open unique provider URLs and record HTTP status for the scored audit."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import httpx
root=Path(sys.argv[1])
items={}
for line in (root/"external-live.jsonl").read_text(encoding="utf-8").splitlines():
    row=json.loads(line)
    for check in row["result"].get("external_verification") or []:
        for source in check["sources"]:
            items.setdefault(source["url"],[]).append(row["id"])
def check(item):
    url,cases=item
    try:
        response=httpx.get(url,follow_redirects=True,timeout=12,headers={"User-Agent":"EvidenceLens local evaluation (https://github.com/saqib-2006/Evidencelens)"})
        return dict(url=url,case_ids=cases,http=response.status_code)
    except httpx.HTTPError as error:
        return dict(url=url,case_ids=cases,error=type(error).__name__)
with ThreadPoolExecutor(max_workers=4) as pool:
    rows=list(pool.map(check,items.items()))
(root/"live-link-checks-final.json").write_text(json.dumps(rows,indent=2))
print(sum(r.get("http")==200 for r in rows),len(rows),flush=True)
