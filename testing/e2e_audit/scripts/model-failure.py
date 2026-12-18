import json,os,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path.cwd()))
os.environ['EVIDENCELENS_OLLAMA_URL']='http://127.0.0.1:1'
from main import app
from fastapi.testclient import TestClient
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp, patch('auth.DATABASE',Path(tmp)/'audit.sqlite3'), TestClient(app) as client:
 account=dict(username='audit-model-fault',password='fixture-password')
 assert client.post('/signup',json=account).status_code==201
 auth={'Authorization':'Bearer '+client.post('/login',json=account).json()['access_token']}
 rows=[]
 for path,payload in (
  ('/ask',{'question':'What is FastAPI?'}),
  ('/analyze',{'content':'The river was very wide in winter.'}),
 ):
  start=time.perf_counter()
  result=client.post(path,json=payload,headers=auth)
  rows.append(dict(route=path,status=result.status_code,body=result.json(),ms=round((time.perf_counter()-start)*1000)))
 (root/'evidence'/'model-failure.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
 assert all(r['status']==503 and r['body']=={'detail':'Local Ollama model is unavailable'} for r in rows),rows
