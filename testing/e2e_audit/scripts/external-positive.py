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


with sync_playwright() as p:
 browser=p.chromium.launch(args=['--disable-crash-reporter','--disable-breakpad'])
 page=browser.new_page(viewport={'width':1440,'height':1000})
 page.goto(workspace)
 sign(page,create=True)
 page.locator('input[type=file]').set_input_files(pdf)
 expect(page.get_by_role('button',name=pdf.name,exact=False)).to_be_visible(timeout=20000)
 switch(page,'Hallucination Analyzer')
 page.get_by_label(pdf.name).check()
 page.get_by_role('checkbox',name='Check external sources',exact=True).check()
 record=analyze(page,'RAG stands for Retrieval-augmented generation.')
 save('external-positive',record)
 page.locator('.analysis-claim > summary').first.click()
 page.screenshot(path=out.parent/'screenshots'/'analyzer-external-positive.png')
 claims=record.get('claims',[])
 citations=[c for claim in claims for c in (claim.get('external_verification') or {}).get('sources',[])]
 for index,source in enumerate(citations):
  link=page.get_by_role('link',name=source['title'],exact=False).first
  expect(link).to_have_attribute('href',source['url'])
  try:
   with page.expect_popup() as event:
    link.click()
   tab=event.value
   tab.wait_for_load_state('domcontentloaded',timeout=15000)
   response=tab.request.get(source['url'],timeout=15000)
   entry=dict(url=source['url'],status=response.status,opened_url=tab.url,excerpt=source['excerpt'])
   tab.close()
  except Exception as error:
   entry=dict(url=source['url'],status=0,error=str(error))
  with (out/'external-links.jsonl').open('a',encoding='utf-8') as file:
   file.write(json.dumps(entry)+'\n')
 print('Analyzer external displayed citations:',len(citations),flush=True)
