from pathlib import Path
import json, os, subprocess, sys, time, uuid
import httpx
from playwright.sync_api import sync_playwright, expect
out=Path(r"C:\Users\SAQIB AHAMED\Documents\Codex\2026-12-11\we\testing\e2e_audit\evidence"); out.mkdir(exist_ok=True)
workspace='http://localhost:15181'
backend='http://127.0.0.1:18031'
sample="RAG was first proposed in 2020. RAG embeddings are typically stored in a vector database. The more reproducible version of Retro is called Retro++."
mixed="RAG was first proposed in 2020. RAG was first proposed in 2021. RAG requires a licensed quantum antenna. Context is retrieved before the response is generated."
username='integration-'+uuid.uuid4().hex[:8]
password=uuid.uuid4().hex
pdf=Path.home()/'Downloads'/'Retrieval-augmented generation -.pdf'
checks={}
def save(name, result):
 (out/(name+'.json')).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
def start_api():
 proc=subprocess.Popen([sys.executable,'-m','uvicorn','main:app','--port','18031'],
     creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
 for _ in range(80):
  try:
   if httpx.get(backend+'/',timeout=1).is_success: return proc
  except httpx.HTTPError: pass
  if proc.poll() is not None: raise RuntimeError('API exited')
  time.sleep(.25)
 proc.terminate()
 raise RuntimeError('API never became ready')
def start_web():
 proc=subprocess.Popen(['node.exe','node_modules/vite/bin/vite.js','preview','--host','localhost','--port','15181','--strictPort','--bypass-lock','--outDir',str(out.parent/'web-build')],
     cwd=Path.cwd()/'frontend',creationflags=subprocess.CREATE_NO_WINDOW,stdout=subprocess.DEVNULL,stderr=subprocess.STDOUT)
 for _ in range(60):
  try:
   if httpx.get(workspace+'/api/',timeout=1).is_success: return proc
  except httpx.HTTPError: pass
  if proc.poll() is not None: raise RuntimeError('Preview exited')
  time.sleep(.25)
 proc.terminate()
 raise RuntimeError('Preview never became ready')
def sign(page, create=False, user=username, secret=password):
 if create: page.get_by_role('button',name='Create an account',exact=True).click()
 page.get_by_label('Username').fill(user)
 page.get_by_label('Password').fill(secret)
 page.get_by_role('button',name='Create account' if create else 'Sign in',exact=True).click()
 expect(page.get_by_role('navigation',name='EvidenceLens modules')).to_be_visible(timeout=20000)
def answer(page, question):
 page.get_by_role('textbox',name='Ask about your document').fill(question)
 with page.expect_response(lambda r:r.url.endswith('/api/answer'),timeout=245000) as response:
  page.get_by_role('button',name='Verify',exact=True).click()
 return response.value.json()
def analyze(page, content):
 page.get_by_label('Content to check').fill(content)
 with page.expect_response(lambda r:r.url.endswith('/api/analyze'),timeout=360000) as response:
  page.get_by_role('button',name='Analyze content').click()
 return response.value.json()
def switch(page, name):
 page.get_by_role('navigation',name='EvidenceLens modules').get_by_role('button',name=name,exact=True).click()


rows=[json.loads(line) for line in (out/'browser-questions.jsonl').read_text(encoding='utf-8').splitlines()]
row=next(r for r in rows if r['id']=='mountain' and r['result'].get('external_verification'))
b=out.parents[2]/'work'/'benchmark_pdfs'/'1910.13461.pdf'
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=out.parent/'web-build'))
Thread(target=server.serve_forever,daemon=True).start()
workspace=f'http://127.0.0.1:{server.server_port}'
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(args=['--disable-crash-reporter','--disable-breakpad'])
  page=browser.new_page(viewport={'width':1440,'height':1000})
  page.add_init_script("sessionStorage.setItem('evidencelens-session', JSON.stringify({username:'Audit replay', token:'synthetic-test-token', expires: Date.now()+60000}));")
  page.route('**/api/documents',lambda route:route.fulfill(json=[dict(id='recorded-pdf',filename=b.name,pages=11,total_chunks=1,chunks=[row['result']['citations'][0]['quote']],chunk_pages=[5])]))
  page.goto(workspace)
  expect(page.get_by_role('button',name=b.name,exact=False)).to_be_visible(timeout=25000)
  page.get_by_role('checkbox',name='Check external sources',exact=True).check()
  page.route('**/api/answer',lambda route:route.fulfill(json=row['result']))
  answer(page,row['question'])
  page.get_by_role('button',name='View external verification').click()
  for summary in page.locator('.external-results .source-item > summary').all(): summary.click()
  destinations=[]
  for source in row['result']['external_verification'][0]['sources']:
   link=page.get_by_role('link',name=source['title'],exact=False).first
   expect(link).to_have_attribute('href',source['url'])
   with page.expect_popup() as popup:link.click()
   tab=popup.value
   tab.wait_for_load_state('domcontentloaded',timeout=15000)
   destinations.append(dict(expected=source['url'],actual=tab.url))
   tab.close()
  page.screenshot(path=out.parent/'screenshots'/'qa-irrelevant-citations.png')
  save('qa-citation-ui-replay',dict(recorded_live_response=True,frontend_replay=True,destinations=destinations))
finally:
 server.shutdown(); server.server_close()


