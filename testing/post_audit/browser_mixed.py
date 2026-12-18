from pathlib import Path
import json, os, subprocess, sys, time, uuid
import httpx
from playwright.sync_api import sync_playwright, expect
out=Path(r"C:\Users\SAQIB AHAMED\Documents\Codex\2026-12-11\we\outputs\post-audit"); out.mkdir(exist_ok=True)
workspace='http://localhost:15183'
backend='http://127.0.0.1:18083'
sample="RAG was first proposed in 2020. RAG embeddings are typically stored in a vector database. The more reproducible version of Retro is called Retro++."
mixed="RAG was first proposed in 2020. RAG was first proposed in 2021. RAG requires a licensed quantum antenna. Context is retrieved before the response is generated."
username='integration-'+uuid.uuid4().hex[:8]
password=uuid.uuid4().hex
pdf=Path.home()/'Downloads'/'Retrieval-augmented generation -.pdf'
checks={}
def save(name, result):
 (out/(name+'.json')).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
def start_api():
 proc=subprocess.Popen([sys.executable,'-m','uvicorn','main:app','--port','18083'],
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
 proc=subprocess.Popen(['node.exe','node_modules/vite/bin/vite.js','preview','--host','localhost','--port','15183','--strictPort','--bypass-lock','--outDir',str(out/'web-build')],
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


api=start_api()
web=start_web()
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(args=['--disable-crash-reporter','--disable-breakpad'])
  page=browser.new_page(viewport={'width':1440,'height':1000})
  page.goto(workspace)
  sign(page,create=True)
  b=out.parents[1]/'work'/'benchmark_pdfs'/'1910.13461.pdf'
  page.locator('input[type=file]').set_input_files(b)
  expect(page.get_by_role('button',name=b.name,exact=False)).to_be_visible(timeout=25000)
  page.get_by_role('checkbox',name='Check external sources',exact=True).check()
  result=answer(page,'What two model components does BART combine, and who was first to walk on the Moon?')
  save('browser-mixed-final',result)
  assert result['status']=='answered' and result['citations'] and 'Armstrong' in result['answer']
  expect(page.get_by_text('PDF and External Answer',exact=True).first).to_be_visible()
  page.get_by_role('button',name='View external verification').click()
  for summary in page.locator('.external-results .source-item > summary').all(): summary.click()
  links=page.locator('.external-results').get_by_role('link')
  assert links.count()>=1
  assert links.first.get_attribute('href')==result['external_verification'][0]['sources'][0]['url']
  page.screenshot(path=out/'browser-mixed-final.png')
finally:
 web.terminate(); web.wait(timeout=12)
 api.terminate(); api.wait(timeout=12)
