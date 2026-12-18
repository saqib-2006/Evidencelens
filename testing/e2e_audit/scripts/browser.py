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


from time import perf_counter
from pypdf import PdfReader
pdf=out.parents[2]/'work'/'benchmark_pdfs'/'1910.13461.pdf'
rag=Path.home()/'Downloads'/'Retrieval-augmented generation -.pdf'
cases=[
 ("doc","What two model components does BART combine?","bidirectional encoder and autoregressive decoder",False),
 ("mixed","What two model components does BART combine, and who was first to walk on the Moon?","bidirectional encoder, autoregressive decoder, Neil Armstrong",True),
 ("moon","Who was the first person to walk on the Moon?","Neil Armstrong",True),
 ("recent","What was the release date of Python 3.14.0?","October 7, 2025",True),
 ("disabled","Who was the first person to walk on the Moon?","document insufficiency",False),
 ("capital","What is the capital of Japan?","Tokyo",True),
 ("ocean","What is the world's largest ocean?","Pacific Ocean",True),
 ("chemical","What is the chemical symbol for gold?","Au",True),
 ("painting","Who painted the Mona Lisa?","Leonardo da Vinci",True),
 ("music","Who composed The Four Seasons?","Antonio Vivaldi",True),
 ("sport","Which country won the 2018 men's FIFA World Cup?","France",True),
 ("mountain","What is the tallest mountain above sea level?","Mount Everest",True),
 ("planet","Which planet is closest to the Sun?","Mercury",True),
 ("novel","Who wrote Pride and Prejudice?","Jane Austen",True),
 ("river","What river flows through Paris?","Seine",True),
 ("language","What is the official language of Brazil?","Portuguese",True),
 ("earth","How many continents are in the seven-continent model?","seven",True),
 ("spacecraft","What was the name of the first artificial satellite?","Sputnik 1",True),
 ("bridge","What city is the Golden Gate Bridge in?","San Francisco",True),
 ("instrument","How many strings does a standard violin have?","four",True),
 ("falcon","What bird is known for the fastest dive?","peregrine falcon",True),
 ("antartic","Who led the first expedition to reach the South Pole?","Roald Amundsen",True),
 ("architecture","Who designed the Sydney Opera House?","Jorn Utzon",True),
]
data=out.parent/'evaluation_dataset.jsonl'
data.write_text(''.join(json.dumps(dict(id=i,question=q,expected=a,external=e,pdf=pdf.name))+'\n' for i,q,a,e in cases),encoding='utf-8')
api=start_api()
web=start_web()
try:
 with sync_playwright() as p:
  browser=p.chromium.launch(args=['--disable-crash-reporter','--disable-breakpad'])
  page=browser.new_page(viewport={'width':1440,'height':1000})
  screenshots=out.parent/'screenshots'
  page.goto(workspace)
  sign(page,create=True)
  page.screenshot(path=screenshots/'authenticated-empty.png')
  def upload(file):
   with page.expect_response(lambda r:r.url.endswith('/api/upload')) as upload_event:
    page.locator('input[type=file]').set_input_files(file)
   assert upload_event.value.ok
   return upload_event.value.json()
  doc=upload(pdf)
  page.reload()
  expect(page.get_by_role('button',name=pdf.name,exact=False)).to_be_visible()
  for key, question, expected, external in cases:
   start=perf_counter()
   try:
    page.get_by_role('checkbox',name='Check external sources',exact=True).set_checked(external)
    result=answer(page,question)
    row=dict(id=key,question=question,expected=expected,external=external,result=result,ms=round((perf_counter()-start)*1000))
    if key in ('doc','mixed','moon','recent','disabled'):
     if key=='doc' and result.get('citations'):
      citation=result['citations'][0]
      page.get_by_role('button',name=f"Page {citation['page']}",exact=True).last.click()
      expect(page.get_by_label(f"PDF page {citation['page']}",exact=True)).to_be_visible()
     page.screenshot(path=screenshots/f'{key}.png')
   except Exception as error:
    row=dict(id=key,error=str(error),ms=round((perf_counter()-start)*1000))
   with (out/'browser-questions.jsonl').open('a',encoding='utf-8') as file:
    file.write(json.dumps(row)+'\n')
   print(key,row.get('result',{}).get('status'),row['ms'],flush=True)
  upload(rag)
  switch(page,'Hallucination Analyzer')
  page.get_by_label(rag.name).check()
  for key, content in [
   ('regression','Sparse vectors contain fewer zeros than dense vectors. Retro can achieve comparable perplexity with a network 25 times smaller. I love learning about artificial intelligence.'),
   ('external-positive','RAG stands for Retrieval-augmented generation.'),
  ]:
   page.get_by_role('checkbox',name='Check external sources',exact=True).set_checked(key=='external-positive')
   result=analyze(page,content); save(key,result)
   if key=='external-positive':
    page.locator('.analysis-claim > summary').first.click()
    for link in page.get_by_role('link').all():
     url=link.get_attribute('href')
     if url.startswith('https://'):
      response=page.request.get(url,timeout=15000)
      with (out/'external-links.jsonl').open('a',encoding='utf-8') as file:
       file.write(json.dumps(dict(url=url,status=response.status))+'\n')
   page.screenshot(path=screenshots/f'analyzer-{key}.png')
finally:
 web.terminate(); web.wait(timeout=12)
 api.terminate(); api.wait(timeout=12)
