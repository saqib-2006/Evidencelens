import json,os
from pathlib import Path
from pypdf import PdfReader
from main import retrieve, RetrievalRequest, clean_text, chunk_text
chunks=[]; pages=[]
for page,pdfpage in enumerate(PdfReader(os.environ['AUDIT_PDF']).pages,1):
 for chunk in chunk_text(clean_text(pdfpage.extract_text() or '')):
  chunks.append(chunk);pages.append(page)
root=Path(os.environ['AUDIT_ROOT'])
rows=[]
for line in (root/'evaluation_dataset.jsonl').read_text(encoding='utf-8').splitlines():
 case=json.loads(line)
 if 'question' not in case:continue
 hits=retrieve(RetrievalRequest(question=case['question'],chunks=chunks,chunk_pages=pages))
 rows.append(dict(id=case['id'],hits=[dict(page=h.page,quote=h.text,chunk=h.chunk_index) for h in hits]))
(root/'evidence'/'bart-retrieved.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
print([(r['id'],len(r['hits'])) for r in rows])
