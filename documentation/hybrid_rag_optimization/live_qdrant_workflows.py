import json,os,sys,time,subprocess,tempfile
from pathlib import Path
import httpx

repo=Path(sys.argv[1])
output=Path(__file__).resolve().parent
exe=next((output/"qdrant").rglob("qdrant.exe"))
with tempfile.TemporaryDirectory(dir=output) as stage:
    stage=Path(stage)
    os.environ.update(QDRANT__SERVICE__HOST="127.0.0.1",QDRANT__SERVICE__HTTP_PORT="16433",
       QDRANT__SERVICE__GRPC_PORT="16434",QDRANT__STORAGE__STORAGE_PATH=str(stage/"storage"),
       EVIDENCELENS_QDRANT_URL="http://127.0.0.1:16433",EVIDENCELENS_RETRIEVAL="hybrid",
       EVIDENCELENS_AUTH_DB=str(stage/"accounts.sqlite3"))
    sys.path.insert(0,str(repo))
    from fastapi.testclient import TestClient
    from evaluation_fixtures import make_pdf
    from main import app
    import hybrid_retrieval as h
    log=(output/"qdrant-server.log").open("w",encoding="utf-8")
    client=httpx.Client(base_url=h.BASE, timeout=25)
    state={}
    def server():
        p=subprocess.Popen([str(exe)],cwd=stage,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        for _ in range(60):
            try:
                if client.get("/readyz").is_success:return p
            except httpx.HTTPError: pass
            if p.poll() is not None:break
            time.sleep(.25)
        p.terminate()
        raise RuntimeError("Qdrant failed readiness")
    def response(resp):
        resp.raise_for_status();return resp.json()
    def count(filters):
        return response(client.post("/collections/"+h.COLLECTION+"/points/count",json={"exact":True,"filter":filters}))["result"]["count"]
    p=server()
    try:
        with TestClient(app) as web:
            def account(name):
                data=dict(username=name,password="fixture-password-only")
                assert web.post("/signup",json=data).status_code==201
                token=web.post("/login",json=data).json()["access_token"]
                return {"Authorization":"Bearer "+token}
            a=account("qdrant-owner-a");b=account("qdrant-owner-b")
            start=time.perf_counter()
            doc=response(web.post("/upload",headers=a,files={"file":("scope.pdf",make_pdf([
              "The copper gauge measured 18 volts. The instrument was calibrated on Monday. Vector retrieval protocol (VRP) organizes search.",
              "The glass tank stores distilled water. It has a capacity of six liters."]), "application/pdf")}))
            state["upload_index_ms"]=round((time.perf_counter()-start)*1000)
            checksum=h.fingerprint(doc["chunks"],doc["chunk_pages"])
            filt=h.scope(1,doc["id"],checksum)
            assert count(filt)==len(doc["chunks"])
            state["indexed_chunks"]=count(filt)
            for _ in range(2):
                subprocess.run([sys.executable,str(repo/"scripts/reindex_documents.py")],cwd=repo,check=True)
                assert count(filt)==len(doc["chunks"])
            state["migration_repeated_without_duplicates"]=True
            payload=dict(question="What voltage did the copper gauge measure?",document_id=doc["id"],chunks=["tampered"],chunk_pages=[99])
            r=web.post("/retrieve",headers=a,json=payload)
            assert r.headers["X-EvidenceLens-Retrieval"]=="hybrid" and response(r)[0]["page"]==1
            assert web.post("/retrieve",headers=b,json=payload).status_code==404
            assert web.post("/retrieve",json=payload).status_code==401
            state["server_retrieval_and_isolation"]=True
            endpoint="/collections/"+h.COLLECTION+"/points"
            points=response(client.post(endpoint+"/scroll",json={"filter":filt,"limit":5,"with_vector":True}))["result"]["points"]
            from uuid import uuid4
            stale={**points[0],"id":str(uuid4()),"payload":{**points[0]["payload"],"checksum":"obsolete","chunk_index":123}}
            response(client.put(endpoint,params={"wait":"true"},json={"points":[stale]}))
            response(client.post(endpoint+"/delete",params={"wait":"true"},json={"points":[points[0]["id"]]}))
            assert count(filt)==len(doc["chunks"])-1
            r=web.post("/retrieve",headers=a,json=payload)
            assert r.headers["X-EvidenceLens-Retrieval"]=="hybrid" and count(filt)==len(doc["chunks"])
            state["partial_repair_and_stale_filter"]=True
            p.terminate();p.wait(timeout=10)
            r=web.post("/retrieve",headers=a,json=payload)
            assert r.headers["X-EvidenceLens-Retrieval"]=="lexical_fallback"
            assert response(r)[0]["page"]==1
            state["lexical_during_outage"]=True
            p=server()
            assert count(filt)==len(doc["chunks"])
            assert web.post("/retrieve",headers=a,json=payload).headers["X-EvidenceLens-Retrieval"]=="hybrid"
            state["persistent_restart"]=True
            answer=response(web.post("/answer",headers=a,json={**payload,"question":"What does VRP stand for?","verify_external":False}))
            assert answer["status"]=="answered" and answer["citations"][0]["page"]==1,answer
            analysis=response(web.post("/analyze",headers=a,json={
                "content":"The copper gauge measured 18 volts.","documents":[
                    {"document_id":doc["id"],"name":"client placeholder","chunks":[],"chunk_pages":[]}
                ]}))
            assert analysis["claims"][0]["verdict"]=="supported",analysis
            assert analysis["claims"][0]["document_evidence"][0]["page"]==1
            state["live_hybrid_answer_and_analyzer_citations"]=True
            state["embedding_dimensions"]=len(h.query_embedding(payload["question"]))
    finally:
        if p.poll() is None:p.terminate();p.wait(timeout=10)
        client.close()
        log.close()
        (output/"live-qdrant-workflows.json").write_text(json.dumps(state,indent=2))
    print(json.dumps(state),flush=True)

