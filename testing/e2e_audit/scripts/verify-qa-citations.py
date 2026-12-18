from pathlib import Path
import sys,json,httpx,re
from urllib.parse import urlsplit
root=Path(sys.argv[1])/'evidence'
rows=[json.loads(line) for line in (root/'browser-questions.jsonl').read_text(encoding='utf-8').splitlines()]
checks=[]
with httpx.Client(timeout=20,follow_redirects=True,headers={'User-Agent':'EvidenceLens audit (https://github.com/saqib-2006/Evidencelens)'}) as client:
 for row in rows:
  for verdict in row.get('result',{}).get('external_verification') or []:
   for source in verdict['sources']:
    item=dict(id=row['id'],url=source['url'],claim=verdict['claim'],excerpt=source['excerpt'],supports_expected_answer=False)
    try:
     page=client.get(source['url'])
     item.update(page_status=page.status_code,final_url=str(page.url))
     response=client.get('https://en.wikipedia.org/w/api.php',params=dict(action='query',pageids=urlsplit(source['url']).query.split('=')[-1],prop='extracts',explaintext=1,exintro=1,format='json',formatversion=2))
     passage=response.json()['query']['pages'][0]['extract']
     item.update(api_status=response.status_code,excerpt_matches=' '.join(source['excerpt'].split()) in ' '.join(passage.split()))
    except (httpx.HTTPError, ValueError, KeyError) as error:
     item['error']=type(error).__name__
    checks.append(item)
(root/'qa-external-content.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
print(checks)
