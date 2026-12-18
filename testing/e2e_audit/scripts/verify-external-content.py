import httpx,json,re,sys
from pathlib import Path
from html import unescape
from urllib.parse import urlsplit,urlunsplit
root=Path(sys.argv[1])/'evidence'
p=root/'external-links.jsonl'
rows=[json.loads(line) for line in p.read_text(encoding='utf-8').splitlines()]
for row in rows:
 if 'opened_url' in row:
  u=urlsplit(row['opened_url'])
  row['opened_url']=urlunsplit((u.scheme,u.netloc,u.path,'' if u.hostname=='europepmc.org' else u.query,''))
p.write_text(''.join(json.dumps(row)+'\n' for row in rows),encoding='utf-8')
verified=[]
sources=[source for item in json.loads((root/'external-positive.json').read_text(encoding='utf-8'))['claims'] for source in item['external_verification']['sources']]
def clean(text):return ' '.join(unescape(re.sub(r'<[^>]*>',' ',text)).split()).casefold()
with httpx.Client(timeout=15,headers={'User-Agent':'EvidenceLens audit (https://github.com/saqib-2006/Evidencelens)'}) as client:
 for source in sources:
  url=source['url']
  try:
   if 'europepmc.org' in url:
    kind,id=url.rsplit('/',2)[-2:]
    response=client.get('https://www.ebi.ac.uk/europepmc/webservices/rest/search',params=dict(query=f'EXT_ID:{id} AND SRC:{kind}',format='json',resultType='core'))
    text=' '.join(x.get('abstractText','') for x in response.json()['resultList']['result'] if x.get('id')==id)
   else:
    pageid=urlsplit(url).query.split('=')[-1]
    response=client.get('https://en.wikipedia.org/w/api.php',params=dict(action='query',pageids=pageid,prop='extracts',explaintext=1,exintro=1,format='json',formatversion=2))
    text=response.json()['query']['pages'][0]['extract']
   verified.append(dict(url=url,api_http=response.status_code,excerpt_matches=clean(source['excerpt']) in clean(text),excerpt=source['excerpt']))
  except Exception as error:verified.append(dict(url=url,error=type(error).__name__))
(root/'external-source-content.json').write_text(json.dumps(verified,indent=2),encoding='utf-8')
print(verified)
