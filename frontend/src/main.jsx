import { createRoot } from 'react-dom/client'
import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import {
  ArrowRight, ArrowUp, BookOpen, Check, ChevronDown, CircleHelp,
  ExternalLink, FileText, Files, Link2, LoaderCircle, LogOut, MessageCircle, Plus,
  ScanLine, Search, ShieldCheck, UploadCloud, X,
} from 'lucide-react'
import '@fontsource/inter/latin-400.css'
import '@fontsource/inter/latin-500.css'
import '@fontsource/inter/latin-600.css'
import '@fontsource/inter/latin-700.css'
import './style.css'
import { request, secureLink } from './api'

const PdfPage = lazy(() => import('./PdfPage'))
const SESSION = 'evidencelens-session'

function readSession() {
  try {
    const session = JSON.parse(sessionStorage.getItem(SESSION))
    return session?.expires > Date.now() ? session : null
  } catch {
    return null
  }
}

function Brand() {
  return <div className="brand"><span className="brand-icon"><ScanLine size={22} /></span><span>Evidence<span>Lens</span></span></div>
}

function Auth({ onSession, notice }) {
  const [create, setCreate] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    const values = new FormData(event.currentTarget)
    const body = { username: values.get('username').trim(), password: values.get('password') }
    try {
      if (create) await request('/signup', { body })
      const result = await request('/login', { body })
      const session = { token: result.access_token, username: body.username.toLowerCase(), expires: Date.now() + result.expires_in * 1000 }
      sessionStorage.setItem(SESSION, JSON.stringify(session))
      onSession(session)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-shell">
      <Brand />
      <section className="auth-card">
        <div className="auth-art"><FileText size={30} strokeWidth={1.6} /><span><Search size={15} /></span></div>
        <h1>{create ? 'Create an account' : 'Welcome back'}</h1>
        <p>{create ? 'Set up your local document workspace.' : 'Sign in to ask questions about your PDFs.'}</p>
        <form onSubmit={submit} key={String(create)}>
          <label>Username<input name="username" autoComplete="username" placeholder="Your username" required minLength={3} maxLength={40} pattern="[A-Za-z0-9_.\-]+" title="Letters, numbers, underscores, dots, and hyphens" /></label>
          <label>Password<input name="password" type="password" autoComplete={create ? 'new-password' : 'current-password'} placeholder={create ? 'At least 8 characters' : 'Your password'} required minLength={8} maxLength={128} /></label>
          {(error || notice) && <p className="error" role="alert">{error || notice}</p>}
          <button className="primary auth-submit" disabled={busy}>{busy ? <LoaderCircle className="animate-spin" size={17} /> : <>{create ? 'Create account' : 'Sign in'}<ArrowRight size={17} /></>}</button>
        </form>
        <p className="auth-switch">{create ? 'Already have an account?' : 'New to EvidenceLens?'} <button type="button" disabled={busy} onClick={() => { setCreate(!create); setError('') }}>{create ? 'Sign in' : 'Create an account'}</button></p>
      </section>
      <p className="local-note"><ShieldCheck size={15} /> Local workspace · No API key required</p>
    </main>
  )
}

function Empty({ hasDocument, onUpload, onPrompt }) {
  return <div className="empty-state">
    <div className="illustration" aria-hidden="true"><div className="paper-back" /><div className="paper-front"><i /><i /><i /><i /></div><div className="illustration-search"><Search size={30} strokeWidth={1.7} /></div><span className="sparkle">✦</span></div>
    <h1>{hasDocument ? 'Your PDF is ready' : 'Ask your documents'}</h1>
    <p>{hasDocument ? 'Ask a question below. EvidenceLens will show the passages behind its answer.' : 'Find answers in your PDFs and see exactly where they came from.'}</p>
    {hasDocument && <div className="question-starters" aria-label="Suggested questions">
      <span>Try asking</span>
      {['What are the main points?', 'How does the document describe its method?'].map((prompt) =>
        <button type="button" key={prompt} onClick={() => onPrompt(prompt)}>{prompt}<ArrowRight size={15} /></button>)}
    </div>}
    {!hasDocument && <>
      <ol className="steps">
        {[[UploadCloud, 'Upload a PDF'], [MessageCircle, 'Ask a question'], [BookOpen, 'Click citations to verify']].map(([Icon, label], index) =>
          <li key={label}><Icon size={19} /><span>{index + 1}. {label}</span></li>)}
      </ol>
      <button className="primary mx-auto" onClick={onUpload}><Plus size={18} /> Upload PDF</button>
    </>}
  </div>
}

function Answer({ entry, active, pickCitation, showExternal }) {
  const data = entry.response
  const answered = data?.status === 'answered'
  return <article className="exchange">
    <div className="question-bubble">{entry.question}</div>
    <div className="answer-card">
      {entry.pending ? <div role="status" className="pending"><LoaderCircle size={17} className="animate-spin" /> Reading your document…</div>
        : entry.error ? <p className="error" role="alert">{entry.error}</p>
        : <>
          <span className={`badge ${answered ? 'success' : 'warning'}`} title={answered ? 'The answer includes evidence from this PDF.' : undefined}>{answered ? <Check size={13} /> : <CircleHelp size={13} />}{answered ? 'Verified Answer' : 'Not Enough Evidence'}</span>
          <p className="answer-text">{data.answer.replace(/\s*\[p\.\s*\d+\]/g, '')}</p>
          {data.citations.length > 0 && <div className="citation-list" aria-label="Page citations">{data.citations.map((cite, index) =>
            <button key={index} className="citation-pill" aria-pressed={active?.entry.id === entry.id && active?.cite === cite} title={cite.text} onClick={(event) => pickCitation(entry, cite, event.currentTarget)}><BookOpen size={14} /> Page {cite.page}</button>)}</div>}
          {!!data.external_verification?.length && <button type="button" className="answer-external" onClick={(event) => showExternal(entry, event.currentTarget)}><Link2 size={15} /> View external verification <ArrowRight size={14} /></button>}
          <details className="verification-details">
            <summary><ShieldCheck size={15} /> How this was verified <ChevronDown size={15} /></summary>
            <ul>
              <li>EvidenceLens searched the uploaded PDF for relevant passages.</li>
              <li>{answered ? 'The cited excerpts match PDF text. Model-generated claims were checked for quantities and supported wording.' : 'The system did not find sufficient support for a cited answer.'}</li>
              <li>{data.external_verification ? 'External claims and source links appear in the separate verification panel.' : 'External verification was not requested or no supported claim was available to check.'}</li>
            </ul>
          </details>
        </>}
    </div>
  </article>
}

function MarkedPassage({ passage, quote }) {
  if (!passage || !quote) return <mark>{quote}</mark>
  const start = passage.indexOf(quote)
  if (start < 0) return <mark>{quote}</mark>
  return <>{passage.slice(0, start)}<mark>{passage.slice(start, start + quote.length)}</mark>{passage.slice(start + quote.length)}</>
}

const verdicts = { supported: 'Supported', contradicted: 'Contradicted', insufficient_evidence: 'Insufficient evidence' }

function Evidence({ active, externalEntry, doc, latest, onClose, drawer, panel, onPanel }) {
  const response = (panel === 'external' ? externalEntry?.response : active?.entry.response) || latest?.response
  const verification = response?.external_verification
  const citation = active?.cite
  const excerpt = useRef(null)
  useEffect(() => {
    const container = excerpt.current
    const highlight = container?.querySelector('mark')
    if (highlight) {
      container.scrollTop += Math.max(0, highlight.getBoundingClientRect().top
        - container.getBoundingClientRect().top - 12)
    }
  }, [citation, panel])
  return <aside className="evidence-panel" aria-label="Evidence and verification" ref={drawer}>
    <div className="evidence-switch">
      <div role="group" aria-label="Evidence view">
        <button type="button" aria-pressed={panel === 'pdf'} onClick={() => onPanel('pdf')}><BookOpen size={15} /> PDF evidence</button>
        <button type="button" aria-pressed={panel === 'external'} onClick={() => onPanel('external')}><Link2 size={15} /> External</button>
      </div>
      {(citation || externalEntry) && <button type="button" className="icon-button evidence-close" onClick={onClose} aria-label="Return to answer"><X size={17} /></button>}
    </div>
    <section aria-labelledby="passage-heading" hidden={panel !== 'pdf'}>
      <header className="panel-heading">
        <div className="panel-icon"><BookOpen size={17} /></div>
        <div><h2 id="passage-heading">Source evidence</h2><p>From the uploaded PDF</p></div>
      </header>
      {citation && doc ? <div className="evidence-content">
        <div className="page-caption"><FileText size={14} /><span>{doc.filename}</span><b>Page {citation.page}</b></div>
        <blockquote ref={excerpt}><MarkedPassage passage={doc.chunks[citation.chunk_index]} quote={citation.quote} /></blockquote>
        <details className="pdf-details" open>
          <summary>View page {citation.page} <ChevronDown size={15} /></summary>
          <Suspense fallback={<p className="hint">Loading PDF viewer…</p>}>
            <PdfPage key={doc.id} file={doc.file} page={citation.page} quote={citation.quote} />
          </Suspense>
        </details>
      </div> : <div className="evidence-empty"><span><FileText size={22} strokeWidth={1.5} /></span><strong>No citation selected</strong><p>Click a page citation in an answer to see the exact passage.</p></div>}
    </section>
    <section className="external-panel" aria-labelledby="external-heading" hidden={panel !== 'external'}>
      <header className="panel-heading"><div className="panel-icon external-icon"><Link2 size={17} /></div><div><h2 id="external-heading">External verification</h2><p>Sources outside this PDF</p></div></header>
      {!verification?.length ? <p className="hint external-hint">Turn on “Check external sources” when you ask a question to see independent sources here.</p>
        : <div className="external-results">{verification.map((item) => <article key={item.claim_index}>
          <span className={`badge ${item.status === 'supported' ? 'success' : item.status === 'contradicted' ? 'conflict' : 'warning'}`}>{verdicts[item.status] || item.status}</span>
          <h3>{item.claim}</h3><p className="hint">{item.reason}</p>
          {item.sources.map((source, i) => {
            const href = secureLink(source.url)
            return <details className="source-item" key={i}><summary>{source.provider} · {verdicts[source.relationship]} <ChevronDown size={14} /></summary>
              {href ? <a href={href} target="_blank" rel="noopener noreferrer">{source.title} <ExternalLink size={13} /></a> : <strong>{source.title}</strong>}
              <blockquote>{source.excerpt}</blockquote>
            </details>
          })}
        </article>)}</div>}
    </section>
  </aside>
}

function Workspace({ session, onLogout }) {
  const input = useRef(null)
  const stream = useRef(null)
  const composerInput = useRef(null)
  const evidenceTrigger = useRef(null)
  const drawer = useRef(null)
  const controller = useRef(new AbortController())
  const busyUploads = useRef(false)
  const [docs, setDocs] = useState([])
  const [selected, setSelected] = useState(null)
  const [history, setHistory] = useState({})
  const [question, setQuestion] = useState('')
  const [external, setExternal] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [drop, setDrop] = useState(false)
  const [error, setError] = useState('')
  const [active, setActive] = useState(null)
  const [externalEntry, setExternalEntry] = useState(null)
  const [panel, setPanel] = useState('pdf')
  const doc = docs.find((item) => item.id === selected)
  const entries = history[selected] || []
  const latest = entries.findLast((entry) => entry.response)
  const pending = entries.some((entry) => entry.pending)

  useEffect(() => {
    if (controller.current.signal.aborted) controller.current = new AbortController()
    return () => controller.current.abort()
  }, [])
  useEffect(() => {
    const frame = stream.current
    frame?.scrollTo({ top: frame.scrollHeight })
  }, [selected, entries.length, pending])

  function select(id) {
    setSelected(id)
    setActive(null)
    setExternalEntry(null)
    evidenceTrigger.current = null
    setPanel('pdf')
    setQuestion('')
  }

  function handleFailure(failure) {
    if (failure.status !== 401) return false
    onLogout('Your session expired. Please sign in again.')
    return true
  }

  async function upload(file) {
    if (!file || busyUploads.current) return
    setError('')
    if (!/\.pdf$/i.test(file.name)) { setError('Choose a PDF file.'); return }
    busyUploads.current = true
    setUploading(true)
    try {
      const body = new FormData()
      body.append('file', file)
      const result = await request('/upload', { body, token: session.token, signal: controller.current.signal })
      const id = crypto.randomUUID()
      setDocs((items) => [...items, { ...result, file, id }])
      select(id)
    } catch (failure) {
      if (failure.name !== 'AbortError' && !handleFailure(failure)) setError(failure.message)
    } finally {
      busyUploads.current = false
      setUploading(false)
    }
  }

  function revealEvidence(trigger) {
    evidenceTrigger.current = trigger
    if (matchMedia('(max-width: 1099px)').matches) {
      requestAnimationFrame(() => drawer.current?.scrollIntoView({ block: 'start' }))
    }
  }

  function pickCitation(entry, cite, trigger) {
    setActive({ entry, cite })
    setExternalEntry(entry)
    setPanel('pdf')
    revealEvidence(trigger)
  }

  function showExternal(entry, trigger) {
    setExternalEntry(entry)
    setPanel('external')
    revealEvidence(trigger)
  }

  function closeEvidence() {
    setActive(null)
    setExternalEntry(null)
    setPanel('pdf')
    evidenceTrigger.current?.focus()
    evidenceTrigger.current = null
  }

  async function ask(event) {
    event.preventDefault()
    const value = question.trim()
    if (!doc || value.length < 3 || pending) return
    const id = crypto.randomUUID()
    const docId = doc.id
    const entry = { id, question: value, pending: true }
    setHistory((current) => ({ ...current, [docId]: [...(current[docId] || []), entry] }))
    setQuestion('')
    function finish(update) {
      setHistory((current) => ({ ...current, [docId]: current[docId].map((item) => item.id === id ? { ...item, pending: false, ...update } : item) }))
    }
    try {
      const response = await request('/answer', {
        body: { question: value, chunks: doc.chunks, chunk_pages: doc.chunk_pages, verify_external: external },
        token: session.token, signal: controller.current.signal,
      })
      finish({ response })
    } catch (failure) {
      if (failure.name !== 'AbortError' && !handleFailure(failure)) finish({ error: failure.message })
    }
  }

  return <>
    <header className="topbar"><Brand /><span className="workspace-label"><span /> Local workspace</span></header>
    <div className="workspace">
      <aside className="document-sidebar" aria-label="Documents">
        <div className="sidebar-top">
          <div className="sidebar-heading"><Files size={17} /><h2>Documents</h2>{docs.length > 0 && <span>{docs.length}</span>}</div>
          <input type="file" ref={input} accept=".pdf,application/pdf" hidden onChange={(e) => { upload(e.target.files[0]); e.target.value = '' }} />
          <button className={`upload-button ${drop ? 'dropping' : ''}`} disabled={uploading} onClick={() => input.current.click()} onDragOver={(e) => { e.preventDefault(); setDrop(true) }} onDragLeave={() => setDrop(false)} onDrop={(e) => { e.preventDefault(); setDrop(false); upload(e.dataTransfer.files[0]) }}>
            {uploading ? <LoaderCircle size={18} className="animate-spin" /> : <Plus size={19} />}<span>{uploading ? 'Uploading…' : 'Upload PDF'}</span>
          </button>
          {error ? <p className="error" role="alert">{error}</p> : <p className="hint drop-hint">or drag and drop a PDF</p>}
          <nav className="document-list" aria-label="Uploaded PDFs">
            {docs.map((item) => <button key={item.id} onClick={() => select(item.id)} aria-current={item.id === selected ? 'true' : undefined} className={item.id === selected ? 'selected' : ''}>
              <span className="file-icon"><FileText size={17} /></span><span className="doc-name"><strong title={item.filename}>{item.filename}</strong><small>{item.pages} {item.pages === 1 ? 'page' : 'pages'}</small></span>
            </button>)}
          </nav>
        </div>
        <div className="profile"><span className="avatar">{session.username.slice(0, 2).toUpperCase()}</span><strong title={session.username}>{session.username}</strong><button className="icon-button" onClick={() => onLogout()} aria-label="Sign out" title="Sign out"><LogOut size={17} /></button></div>
      </aside>
      <main className="question-panel">
        <header className="question-header"><div className="panel-icon"><MessageCircle size={17} /></div><div><h2>Document Q&amp;A</h2><p title={doc?.filename}>{doc?.filename || 'Upload a PDF to begin'}</p></div></header>
        <div className={`stream ${entries.length ? '' : 'stream-empty'}`} ref={stream} aria-live="polite">
          {entries.length ? entries.map((entry) => <Answer key={entry.id} entry={entry} active={panel === "pdf" ? active : null} pickCitation={pickCitation} showExternal={showExternal} />)
            : <Empty hasDocument={Boolean(doc)} onUpload={() => input.current.click()} onPrompt={(prompt) => { setQuestion(prompt); composerInput.current?.focus() }} />}
        </div>
        <form className="composer" onSubmit={ask}>
          <div className="composer-box"><label className="sr-only" htmlFor="question">Ask about your document</label>
            <input ref={composerInput} id="question" type="text" maxLength={2000} placeholder="Ask a question about your document..." value={question} onChange={(e) => setQuestion(e.target.value)} disabled={!doc} />
            <button type="submit" className="primary send" disabled={!doc || question.trim().length < 3 || pending} aria-label="Send question"><ArrowUp size={21} /></button></div>
          <label className="external-toggle"><input type="checkbox" checked={external} onChange={(e) => setExternal(e.target.checked)} disabled={!doc} /> Check external sources</label>
        </form>
      </main>
      <Evidence active={active} externalEntry={externalEntry} doc={doc} latest={latest} onClose={closeEvidence} drawer={drawer} panel={panel} onPanel={setPanel} />
    </div>
  </>
}

function App() {
  const [session, setSession] = useState(readSession)
  const [notice, setNotice] = useState('')
  function logout(message = '') {
    sessionStorage.removeItem(SESSION)
    setNotice(message)
    setSession(null)
  }
  return session ? <Workspace session={session} onLogout={logout} /> : <Auth notice={notice} onSession={(value) => { setNotice(''); setSession(value) }} />
}

createRoot(document.getElementById('root')).render(<App />)
