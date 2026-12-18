import httpx,json,time,uuid
from pathlib import Path
out=Path(__file__).resolve().parents[1]/'evidence'
pdf=Path.home()/'Downloads'/'Retrieval-augmented generation -.pdf'
cases=[
 ('direction','Sparse vectors contain fewer zeros than dense vectors.','contradicted',3,'contain fewer zeros'),
 ('modal','Retro can achieve comparable perplexity with a network 25 times smaller.','supported',4,'25-time'),
 ('certainty','Retro achieves comparable perplexity with a network 25 times smaller.','insufficient_evidence',None,None),
 ('quantity','Retro can achieve comparable perplexity with a network 250 times smaller.','insufficient_evidence',None,None),
 ('proposal','RAG was first proposed in 2020.','supported',1,'first proposed'),
 ('wrong-date','RAG was first proposed in 2021.','contradicted',1,'first proposed'),
 ('name','The more reproducible version of Retro is called Retro++.','supported',4,'Retro++'),
 ('missing','RAG requires a licensed quantum antenna.','insufficient_evidence',None,None),
 ('opinion','I love learning about artificial intelligence.','excluded',None,None),
]
with (out.parent/'evaluation_dataset.jsonl').open('a',encoding='utf-8') as dataset:
 for k,c,v,p,a in cases:
  dataset.write(json.dumps(dict(id=k,input=c,label=v,gold_page=p,gold_anchor=a,pdf=pdf.name))+'\n')
with httpx.Client(base_url='http://127.0.0.1:18031',timeout=570) as h:
 auth={'username':'audit-stress-'+uuid.uuid4().hex[:8],'password':uuid.uuid4().hex}
 assert h.post('/signup',json=auth).status_code==201
 headers={'Authorization':'Bearer '+h.post('/login',json=auth).json()['access_token']}
 metadata=h.post('/upload',files={'file':(pdf.name,pdf.read_bytes(),'application/pdf')},headers=headers).json()
 docs=[dict(name=pdf.name,chunks=metadata['chunks'],chunk_pages=metadata['chunk_pages'])]
 for trial, subset in enumerate([cases[:4],cases[4:],cases[:3],cases[:3]]):
  start=time.perf_counter()
  r=h.post('/analyze',headers=headers,json={'content':' '.join(c[1] for c in subset),'documents':docs})
  row=dict(trial=trial,ids=[c[0] for c in subset],ms=round((time.perf_counter()-start)*1000),http=r.status_code,result=r.json())
  with (out/'live-stress.jsonl').open('a',encoding='utf-8') as file:
   file.write(json.dumps(row)+'\n')
  print(trial,r.status_code,row['ms'],flush=True)
