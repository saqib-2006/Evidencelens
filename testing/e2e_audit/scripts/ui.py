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
 page=browser.new_page(viewport={'width':390,'height':844}, reduced_motion='reduce')
 page.goto(workspace)
 sign(page,create=True)
 navigation=page.get_by_role('navigation',name='EvidenceLens modules')
 analyzer=navigation.get_by_role('button',name='Hallucination Analyzer')
 analyzer.focus()
 page.keyboard.press('Enter')
 expect(page.get_by_role('heading',name='Hallucination Analyzer')).to_be_visible()
 expect(page.get_by_role('button',name='Analyze content')).to_be_disabled()
 assert page.evaluate('document.documentElement.scrollWidth')<=390
 page.get_by_role('button',name='Toggle color theme').focus()
 page.keyboard.press('Enter')
 page.screenshot(path=out.parent/'screenshots'/'keyboard-mobile.png')
 page.reload()
 expect(page.get_by_role('heading',name='Hallucination Analyzer')).to_be_visible()
 analyzer_logout_visible=page.get_by_role('button',name='Sign out').is_visible()
 switch(page,'Document Intelligence')
 page.get_by_role('button',name='Documents',exact=True).click()
 page.get_by_role('button',name='Sign out').click()
 sign(page)
 expect(page.get_by_role('navigation',name='EvidenceLens modules')).to_be_visible()
 save('ui-checks',dict(keyboard_module=True,empty_analyzer_disabled=True,mobile_no_overflow=True,theme_keyboard=True,refresh_preserves_module=True,sign_out_sign_in=True, analyzer_logout_visible=analyzer_logout_visible))

