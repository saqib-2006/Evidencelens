import asyncio,json,sys,tempfile,time,uuid
from pathlib import Path
from unittest.mock import AsyncMock,patch
import httpx
from pypdf import PdfWriter
from io import BytesIO
sys.path.insert(0,str(Path.cwd()))
from evaluation_fixtures import make_pdf
from verification import verify_claim
out=Path(__file__).resolve().parents[1]/'evidence'
records=[]
def record(id,expected,actual,start,**extra):
 records.append(dict(id=id,expected=expected,actual=actual,pass_=expected==actual,ms=round((time.perf_counter()-start)*1000),**extra))
def check(id,expected,request):
 start=time.perf_counter()
 response=request()
 record(id,expected,response.status_code,start)
 return response
with httpx.Client(base_url='http://127.0.0.1:18031',timeout=60) as h:
 check('health',200,lambda:h.get('/'))
 def account():
  data=dict(username='audit-'+uuid.uuid4().hex[:10],password=uuid.uuid4().hex)
  check('signup',201,lambda:h.post('/signup',json=data))
  check('duplicate-signup',409,lambda:h.post('/signup',json=data))
  check('wrong-password',401,lambda:h.post('/login',json={**data,'password':'invalid-password'}))
  return {'Authorization':'Bearer '+check('login',200,lambda:h.post('/login',json=data)).json()['access_token']}
 auth=account()
 other=account()
 for path in ('ask','answer','upload','retrieve','analyze'):
  check('no-session-'+path,401,lambda:h.post('/'+path,json={}))
 def upload(id,name,raw,expected):
  return check(id,expected,lambda:h.post('/upload',headers=auth,files={'file':(name,raw,'application/pdf')}))
 good=make_pdf(['Copper sensors recorded exactly 18 volts. The lab completed the first trial in April.',
 'Silver sensors recorded exactly 9 volts. The lab used a separate battery in the second trial.'])
 doc=upload('two-page','measurements.pdf',good,200).json()
 upload('duplicate-pdf','measurements.pdf',good,200)
 upload('corrupt-pdf','bad.pdf',b'%PDF-1.4\ncorrupt',400)
 upload('unsupported','bad.txt',b'text document',400)
 upload('empty-upload','empty.pdf',b'',400)
 writer=PdfWriter(); writer.add_blank_page(612,792)
 buffer=BytesIO(); writer.write(buffer)
 upload('blank-page','blank.pdf',buffer.getvalue(),400)
 writer.encrypt('fixture-password'); buffer=BytesIO(); writer.write(buffer)
 upload('encrypted','encrypted.pdf',buffer.getvalue(),400)
 check('cross-account-pdf',404,lambda:h.get('/documents/'+doc['id']+'/pdf',headers=other))
 check('own-pdf',200,lambda:h.get('/documents/'+doc['id']+'/pdf',headers=auth))
 for name,q,page in (
 ('exact','How many volts did copper sensors record?',1),
 ('paraphrase','What was the voltage measured by the silver sensors?',2),
 ('typo','How many vollts did silvr sensors record?',2),
 ('comparison','Compare copper and silver sensor voltage.',None),
 ('absent','Who wrote Pride and Prejudice?',0),
 ):
  start=time.perf_counter()
  resp=h.post('/retrieve',headers=auth,json=dict(question=q,chunks=doc['chunks'],chunk_pages=doc['chunk_pages'],limit=2))
  hits=resp.json()
  pages=[row['page'] for row in hits] if resp.is_success else []
  expectation=[1,2] if page is None else ([] if page==0 else [page])
  actual=sorted(set(pages)) if page is None or page==0 else pages[:1]
  record('retrieve-'+name,expectation,actual,start,question=q,hits=hits)
 check('malformed-json',422,lambda:h.post('/answer',headers={**auth,'Content-Type':'application/json'},content='{'))
 check('too-long',422,lambda:h.post('/ask',headers=auth,json={'question':'a'*2001}))
 for origin, expected in [('http://localhost:5173',200),('https://untrusted.example',400)]:
  check('cors-'+origin,expected,lambda:h.options('/signup',headers={'Origin':origin,'Access-Control-Request-Method':'POST'}))
async def faults():
 for label, error in [('network',httpx.ConnectError('controlled')),('timeout',httpx.ReadTimeout('controlled')),
                      ('provider-invalid',ValueError('controlled'))]:
  start=time.perf_counter()
  with patch('verification.lookup',new=AsyncMock(side_effect=error)),patch('verification.lookup_pubmed',new=AsyncMock(side_effect=error)):
   async with httpx.AsyncClient() as client:
    result=await verify_claim(client,0,'Neil Armstrong first walked on the Moon.')
  record('provider-'+label,True,result.status=='insufficient_evidence' and not result.sources and 'unavailable' in result.reason.lower(),start,result=result.model_dump(),controlled=True)
asyncio.run(faults())
(out/'remote-api.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
print(len(records),sum(r['pass_'] for r in records))
