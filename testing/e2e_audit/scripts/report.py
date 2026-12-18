import csv,json,statistics,math
from pathlib import Path
root=Path(__file__).resolve().parents[1]
e=root/'evidence'
def load(path,default):
 p=e/path
 return json.loads(p.read_text(encoding='utf-8-sig')) if p.exists() and p.stat().st_size else default
def lines(path):
 p=e/path
 return [json.loads(s) for s in p.read_text(encoding='utf-8-sig').splitlines() if s.strip()] if p.exists() else []
def write(name,body):
 (root/(name+'.md')).write_text(body+'\n',encoding='utf-8')
def pct(a,b):
 return f'{a}/{b} ({a/b:.1%})' if b else 'N/A (no observations)'
def stats(ns):
 if not ns: return 'N/A'
 v=sorted(ns)
 return f'n={len(v)}, min {v[0]/1000:.3f}s, median {statistics.median(v)/1000:.3f}s, mean {statistics.mean(v)/1000:.3f}s, p95 {v[math.ceil(.95*len(v))-1]/1000:.3f}s, max {v[-1]/1000:.3f}s'
api=load('remote-api.json',[])
ui=load('ui-checks.json',{})
model_fail=load('model-failure.json',[])
viewer=load('viewer-checks.json',{})
untrusted=load('untrusted-document.json',{})
browser=list({r['id']:r for r in (lines('browser-questions.jsonl')+lines('zero-hit-browser.jsonl'))}.values())
absent=[r for r in browser if r.get('external') and r['id']!='mixed' and 'result' in r]
stress=lines('live-stress.jsonl')
reg=load('regression.json',{})
positive=load('external-positive.json',{})
links=lines('external-links.jsonl')
content_checks=load('external-source-content.json',[])
qa_content=load('qa-external-content.json',[])
frozen=load('analyzer-frozen/held_out.json',{})
checkpoint=load('analyzer-frozen/held_out.checkpoint.json',{})
frozen_metrics=frozen.get('real_pdf',{})
extcalls=sum(bool(r['result'].get('external_verification')) for r in absent)
zero_hit=sum(r.get('cohort')=='no lexical hits' for r in absent)
extsources=sum(sum(len(c.get('sources',[])) for c in (r['result'].get('external_verification') or [])) for r in absent)
refused=sum(r['result'].get('status')=='insufficient_evidence' for r in absent)
dataset={x['id']:x for x in (json.loads(s) for s in (root/'evaluation_dataset.jsonl').read_text(encoding='utf-8').splitlines() if s)}
analyzed=[]
for trial in stress:
 response=trial['result']
 for id in trial['ids']:
  row=dataset[id]
  pred=next((c for c in response.get('claims',[]) if c['text'].strip('.').casefold()==row['input'].strip('.').casefold()),None)
  excluded=any(c['text'].strip('.').casefold()==row['input'].strip('.').casefold() for c in response.get('excluded',[]))
  verdict=pred['verdict'] if pred else ('excluded' if excluded else 'missing')
  cites=pred.get('document_evidence',[]) if pred else []
  citation_ok=any(c['page']==row['gold_page'] and (row['gold_anchor'] or '').casefold() in c['quote'].casefold().replace('\n',' ') and c['relationship']==row['label'] for c in cites) if row['gold_page'] else None
  analyzed.append(dict(trial=trial['trial'],id=id,expected=row['label'],actual=verdict,pass_=verdict==row['label'],citation_ok=citation_ok,prediction=pred,expected_page=row['gold_page'],expected_anchor=row['gold_anchor'],batch_ms=trial['ms']))
first=[r for r in analyzed if r['trial']<2]
repeat_a={r['id']:r for r in analyzed if r['trial']==2}
repeat_b={r['id']:r for r in analyzed if r['trial']==3}
repeat_ids=repeat_a.keys() & repeat_b.keys()
consistent=sum(repeat_a[k]['actual']==repeat_b[k]['actual'] for k in repeat_ids)
repeat_cites=sum((repeat_a[k]['prediction'] or {}).get('document_evidence')==(repeat_b[k]['prediction'] or {}).get('document_evidence') for k in repeat_ids)
decisive=[r for r in first if r['citation_ok'] is not None]
metrics=[
 ('API checks',sum(r['pass_'] for r in api),len(api)),
 ('Out-of-document external retrieval trigger',extcalls,len(absent)),
 ('Zero-hit Q&A external retrieval trigger',0,zero_hit),
 ('Out-of-document external citations returned',extsources,None),
 ('Out-of-document false refusals',refused,len(absent)),
 ('Out-of-document correctly externally grounded',0,len(absent)),
 ('Q&A external citation relevance to the requested answer',0,extsources),
 ('Q&A provider API excerpt match',sum(r.get('excerpt_matches',False) for r in qa_content),len(qa_content)),
 ('Analyzer provider API excerpt match',sum(r.get('excerpt_matches',False) for r in content_checks),len(content_checks)),
 ('Analyzer external link HTTP success',sum(200<=r['status']<300 for r in links),len(links)),
 ('RAG historical stress end-to-end verdicts including exclusion',sum(r['pass_'] for r in first),len(first)),
 ('RAG historical stress gold citation anchors',sum(bool(r['citation_ok']) for r in decisive),len(decisive)),
 ('Repeated identical Analyzer verdicts',consistent,len(repeat_ids)),
 ('Repeated identical Analyzer citation lists',repeat_cites,len(repeat_ids)),
 ('Frozen verdict accuracy',frozen_metrics.get('pdf',{}).get('correct'),frozen_metrics.get('claims')),
]
with (root/'metrics.csv').open('w',encoding='utf-8',newline='') as file:
 writer=csv.writer(file);writer.writerow(['metric','numerator','denominator','ratio'])
 for key,num,den in metrics:writer.writerow([key,num,den,num/den if den and num is not None else ''])
(root/'test_results.json').write_text(json.dumps(dict(api=api,browser=browser,stress=analyzed,analyzer_browser_historical=reg,analyzer_external=positive,external_links=links,qa_external_content=qa_content,ui=ui,viewer=viewer,untrusted_document=untrusted,model_failure=model_fail,frozen_metrics=frozen_metrics),indent=2),encoding='utf-8')
ext=['# External retrieval and citation results','',
'**FAIL: external-grounded Q&A.** The toggle verifies drafted PDF claims and cannot retrieve an answer for a question lacking a validated PDF citation. One reply incorrectly rated itself answered and sent a refusal for claim verification, yielding two unrelated links. The API branch returns before provider calls. [Source](../../main.py#L392).',
'',f'{len(absent)} externally answerable questions returned a browser API response, including {zero_hit} selected before execution for having zero lexical hits. The latter cohort isolates the no-hit path and is intentionally not representative of typical questions. Trigger success counts observed provider verification in the response per eligible question: {pct(extcalls,len(absent))}. False refusal counts eligible questions returning insufficient evidence: {pct(refused,len(absent))}. Externally grounded accuracy: {pct(0,len(absent))}.',
f'The one external call verified a misleading PDF-derived refusal rather than the question. Both returned Wikipedia citations were irrelevant to the requested answer. Citation completeness for the required external answers is {pct(0,len(absent))}. [Q&A source checks](evidence/qa-external-content.json). A controlled UI replay of the captured live response confirmed both links rendered and opened; see [browser replay](evidence/qa-citation-ui-replay.json) and [screenshot](screenshots/qa-irrelevant-citations.png).',
'',f'Browser question latency: {stats([r["ms"] for r in browser])}.',
'','| Case | Question | Expected | Actual | PDF citations | External links | ms |','|---|---|---|---|---:|---:|---:|']
for r in browser:
 x=r.get('result',{})
 ext.append(f"| {r['id']} | {r.get('question','—')} | {r.get('expected','—')} | {x.get('answer',x.get('detail',r.get('error','—')))} | {len(x.get('citations',[]))} | {sum(len(c.get('sources',[])) for c in (x.get('external_verification') or []))} | {r['ms']} |".replace('\n',' '))
ext+=['','Ground truth for mandatory examples: [NASA Moon landing](https://www.nasa.gov/mission/apollo-11/) and [Python 3.14.0 release](https://www.python.org/downloads/release/python-3140/). These references were used for scoring; the app did not provide them.',
'','## Acceptance scenarios\n\n- Document-only: PARTIAL. The BART answer cited page 1 and abstained from provider verification. It omitted the encoder and decoder role names.\n- Mixed: FAIL. Neither BART nor Moon evidence was returned.\n- Completely out of document: FAIL. The zero-hit cohort produced PDF-only refusals.\n- Unrelated Moon question: FAIL with external mode on.\n- Recent Python 3.14.0 release: FAIL; the local model became unavailable before any external evidence was displayed.\n- External disabled: PASS for the repeated Moon question; insufficient evidence and no citations.\n- Service failure: PASS in controlled verifier tests; the browser external fallback is absent.\n- Citation integrity: FAIL for the Q&A false-answer case. The genuine URLs and excerpts are unrelated to the requested answer; Analyzer positive control is independently verified.\n\n## Positive control: Analyzer external verification','']
for claim in positive.get('claims',[]):
 for s in (claim.get('external_verification') or {}).get('sources',[]):
  ext.append(f"- {claim['text']} — {s['relationship']}. {s['excerpt']} [{s['provider']}]({s['url']})")
ext+=['',f'Direct source HTTP success after clicking the browser links: {pct(sum(200<=r["status"]<300 for r in links),len(links))}. Three Europe PMC browser destinations returned HTTP 403 on this host while Wikipedia opened. The exact excerpts were independently checked against public provider APIs: {pct(sum(r.get("excerpt_matches",False) for r in content_checks),len(content_checks))}. [Link opens](evidence/external-links.jsonl) · [Provider content checks](evidence/external-source-content.json).',
'','## Failure controls','',
'Injected connect failure, timeout and invalid provider response at the external verification boundary; these are controlled tests, distinct from real provider and application browser runs. See [API evidence](evidence/remote-api.json).',
'','[Browser API responses](evidence/browser-questions.jsonl) · [Screenshots](screenshots/) · [Execution log](evidence/browser.log)']
write('EXTERNAL_RETRIEVAL_AND_CITATION_RESULTS','\n'.join(ext))
write('RAG_EVALUATION_RESULTS','# Retrieval and document Q&A\n\nThe retrieval path ranks normalized lexical overlap with document-frequency weights. No embeddings, vector database, or separate reranker are implemented in this path. The upload accepts PDFs with extractable text; OCR and document deletion are not implemented. Independent retrieval used two known pages. The expected top page was checked for keyword, paraphrase and typo queries. Comparison required both pages; absence required an empty result.\n\n'+'\n'.join(f"- {r['id']}: expected {r['expected']}; observed {r['actual']} ({r['ms']} ms)." for r in api if r['id'].startswith('retrieve-'))+'\n\nBART document Q&A and external comparison are in the [browser results](EXTERNAL_RETRIEVAL_AND_CITATION_RESULTS.md). This is a targeted sample; corpus-scale precision@K and MRR remain unmeasured.')
write('HALLUCINATION_ANALYZER_RESULTS','# Analyzer results\n\nFirst two batches score unique historical cases by exact claim match, label and the gold page/anchor for decisive claims. Repeat batches are separate.\n\n'+'\n'.join(f"- Trial {r['trial']} {r['id']}: {r['expected']} → {r['actual']}; citation match {r['citation_ok']}." for r in analyzed)+f'\n\nRepeated identical input: {pct(consistent,len(repeat_ids))} matching verdicts and {pct(repeat_cites,len(repeat_ids))} matching full citation lists. Timeouts count as incomplete end-to-end cases, separately visible in the HTTP evidence.\n\nFrozen run: {frozen_metrics.get("claims",0)} scored claims, {len(checkpoint.get("groups",[]))} checkpoint batches. See [frozen output](evidence/analyzer-frozen/) and [machine-readable details](test_results.json). Confidence scores are unavailable.')
write('AI_EVALUATION_RESULTS','# AI evaluation results\n\n'+'\n'.join(f'- {k}: {pct(n,d) if d and n is not None else (n if n is not None else "N/A")}.' for k,n,d in metrics)+f'\n\nFrozen per-class and confusion results: `{json.dumps(frozen_metrics.get("pdf",{}))}`. Atomic matches and span detection are independent of verdict scoring. [Metrics CSV](metrics.csv).')
write('PERFORMANCE_BENCHMARK','# Performance benchmark\n\n- Browser Q&A: '+stats([r['ms'] for r in browser])+'\n- Zero-hit browser cohort: '+stats([r['ms'] for r in browser if r.get('cohort')=='no lexical hits'])+'\n- Other browser Q&A: '+stats([r['ms'] for r in browser if r.get('cohort')!='no lexical hits'])+'\n- Ingestion tests including rejections: '+stats([r['ms'] for r in api if 'pdf' in r['id'] or r['id'] in ('encrypted','blank-page','unsupported','empty-upload')])+'\n- Independent retrieval: '+stats([r['ms'] for r in api if r['id'].startswith('retrieve-')])+'\n- Analyzer live batches: '+stats([r['ms'] for r in stress])+f'\n- Frozen median PDF batch: {frozen.get("median_batch_ms","unavailable")} ms.\n\nBrowser, Analyzer, and frozen jobs shared the local model during part of this run. Nearest-rank p95 is descriptive for small samples. Stage-level inference, cold loading, utilization over time and leak testing remain unmeasured. [Hardware and models](evidence/environment.json).')
write('SECURITY_AUDIT','# Security and privacy audit\n\nLocal, non-destructive checks covered authentication, CORS, validation and a separate account requesting a protected PDF. No credentials or bearer tokens are retained in the report.\n\n'+'\n'.join(f"- {r['id']}: HTTP {r['actual']}." for r in api if r['id'].startswith(('no-session','cross-account','cors','wrong-password')))+'\n\nThe browser sends claims to the local API. When external checks are enabled, the API can send claim terms to configured public providers. Dependency scan results are recorded in evidence when available. This is a partial assessment; XSS/injection, extended adversarial content, session revocation, load and database failures were not comprehensively verified. The upload handler reads the entire file into memory without an application-level size check. npm production audit reported zero known advisories in the returned snapshot; pip-audit was unavailable.')
write('BUG_AND_FAILURE_REGISTER','# Bug and failure register\n\n| ID | Severity | Finding | Reproduction and target regression |\n|---|---|---|---|\n| EL-001 | High | External answering is unreachable without a valid PDF answer | Upload BART and ask the Moon question with external checks enabled. Require a correct answer and at least one opened, relevant non-PDF citation. |\n| EL-002 | High | A mixed question loses available PDF evidence | Ask the compound BART/Moon question. Require separately sourced subanswers with PDF and external citation provenance. |\n| EL-003 | Medium | Misspelled retrieval ranks the wrong page first | Ask the silver sensor voltage query with “vollts” and “silvr”. Require page 2 first. |\n| EL-004 | Low | Sign-out absent inside Analyzer | On mobile, switch to Document Intelligence and open Documents to sign out. Add a global account control. |\n| EL-007 | High | Refusal presented as a verified answer and sent to external verification | Ask for the tallest mountain with BART selected. An unrelated PDF quote is cited and Denali and Nanga Parbat appear as contradictions. Require refusal or a correctly grounded Everest answer with no unrelated PDF citations. |\n| EL-006 | Medium | Europe PMC citation destination denied access in this environment | Three genuine article URLs returned HTTP 403 while the provider API supplied the cited abstracts. Show provenance and handle inaccessible link targets explicitly. |\n| EL-005 | Medium | Upload handler lacks a size guard (static finding) | Confirm bounded upload and return an actionable rejection above the configured limit using safe fixture sizes. |\n\n[Raw browser responses](evidence/browser-questions.jsonl) · [API evidence](evidence/remote-api.json).')
write('ROOT_CAUSE_ANALYSIS','# Root cause analysis\n\n- **EL-001 confirmed.** [Answer route](../../main.py#L392) performs PDF retrieval and quote validation before its external call at line 435. Both insufficiency exits bypass the toggle. The verifier checks drafted claims and supplies no answer-generation path for the original question.\n- **EL-002 confirmed at route level.** The same route reviews the full user question against PDF passages and treats lack of a validated answer as terminal. Mixed questions return no partial answer in the observed case. Query decomposition and per-subquestion evidence routing are absent from this branch.\n- **EL-007 confirmed.** The generated wording not mentioned in this passage falls outside the absence-detection pattern at main.py:423–432. The page 5 quote contains unrelated model evaluation text. The wording is nevertheless passed as an external fact at line 438.\n- **EL-003 observed.** Exact and paraphrase controls found the expected page. The typo case surfaced the wrong first page. Retrieval scores overlapping normalized terms, lacks typo-tolerant or embedding retrieval, and ties preserve earlier chunks. Both chunks overlap the surviving query term in this test.\n\nExtraction, citation validation, and semantic decisions are distinct. Inspect per-row gold anchors and raw predictions before attributing a frozen error to retrieval.')
write('DEPLOYMENT_READINESS','# Deployment readiness\n\n| Environment | Assessment |\n|---|---|\n| Academic demonstration | PARTIAL. Use measured PDF workflows and disclose external answering and accuracy limits. |\n| Local personal use | PARTIAL. Use citations to verify important answers and treat unresolved claims as unresolved. |\n| Public beta | FAIL. External acceptance and reliability gates remain open. |\n| Production | FAIL. Security and operational checks are incomplete. |\n\nReact production build and isolated API/proxy communication were exercised. Compose defines FastAPI, web proxy, Ollama and a durable SQLite volume. Docker availability is recorded in [environment.json](evidence/environment.json); container restart and clean deployment are BLOCKED when Docker is unavailable. Kubernetes is NOT IMPLEMENTED in the inspected checkout.')
write('PRIORITIZED_IMPROVEMENT_PLAN','# Prioritized improvement plan\n\n1. Implement genuine external answering when authorized, with per-claim source provenance and clear outage states. Keep acceptance thresholds independent of test labels.\n2. Split mixed questions into verifiable subquestions and score each against its own evidence.\n3. Improve extraction stability, typo handling and citation recall using development-only cases. Rerun frozen labels unchanged.\n4. Run repeatability, adversarial and production security checks and verify a clean Docker install before release.')
write('MASTER_E2E_TEST_REPORT',f'''# EvidenceLens end-to-end audit

Branch `main`, base commit `30b48b24655948967834d6d10929d15183c92b5b`. Audited the working tree, including its existing uncommitted implementation. Application source was not edited. Runs used a separate SQLite database and local Qwen3:4B.

**Readiness: PARTIAL for academic demonstrations and local use. FAIL for public beta and production.**

- Existing regression suite: 75 passed. Frontend type check and production build passed.
- API and controlled provider checks: {pct(sum(r['pass_'] for r in api),len(api))}.
- External-only Q&A: {pct(0,len(absent))} correctly externally grounded. The external toggle only verifies a PDF-grounded answer after drafting.
- Frozen Analyzer: {pct(frozen_metrics.get('pdf',{}).get('correct',0),frozen_metrics.get('claims',0))} verdict accuracy. Citation recall: {frozen_metrics.get('citation_recall','unavailable')}. {len(checkpoint.get('groups',[]))} frozen batches recorded.
- Known retrieval failure: the deliberately misspelled voltage query ranked the wrong page first.
- Browser Q&A timing: {stats([r['ms'] for r in browser])}.

- Isolated missing-model checks: {len(model_fail)} logged responses. PDF viewer smoke check: {json.dumps(viewer)}. Untrusted document probe passed: {untrusted.get('pass_', 'pending')}. Browser UI checks: {json.dumps(ui)}.

## Coverage limits

This audit records actual samples, including the completed 24-claim frozen run. It does not meet the requested breadth of 100 diverse claims, 50 Q&A cases, 30 adversarial cases, and 10 full journeys. The mandatory twenty-case external cohort completed. Additional browser questions were stopped after the mandatory cases and frozen run because model-bound requests ran up to two minutes and timed out under overlapping load. Exhaustive accessibility, image-only scans, large-file stress, full dependency coverage, and Docker startup remain unverified. Browser app evidence and controlled provider failures are reported separately.

## Reports

- [Test plan](TEST_PLAN.md) · [Coverage matrix](FEATURE_COVERAGE_MATRIX.md)
- [AI evaluation](AI_EVALUATION_RESULTS.md) · [Analyzer](HALLUCINATION_ANALYZER_RESULTS.md) · [RAG](RAG_EVALUATION_RESULTS.md)
- [Mandatory external acceptance](EXTERNAL_RETRIEVAL_AND_CITATION_RESULTS.md) · [Performance](PERFORMANCE_BENCHMARK.md)
- [Security](SECURITY_AUDIT.md) · [Bug register](BUG_AND_FAILURE_REGISTER.md) · [Root causes](ROOT_CAUSE_ANALYSIS.md)
- [Deployment](DEPLOYMENT_READINESS.md) · [Improvement plan](PRIORITIZED_IMPROVEMENT_PLAN.md)
- [Dataset](evaluation_dataset.jsonl) · [Raw test results](test_results.json) · [Chart-ready metrics](metrics.csv)
'''.replace('{{}}','{}'))











