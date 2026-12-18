import { createRoot } from 'react-dom/client'
import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import {
  ArrowRight, ArrowUp, BookOpen, Check, ChevronDown, CircleHelp,
  ExternalLink, FileText, Files, Link2, LoaderCircle, LogOut, MessageCircle, Plus,
  ScanLine, Search, ShieldCheck, UploadCloud, X,
} from 'lucide-react'
import '@fontsource-variable/geist'
import '@fontsource-variable/geist-mono'
import '@fontsource-variable/newsreader'
import './style.css'
import './editorial.css'
import { AnimatedThemeToggler } from '@/components/ui/animated-theme-toggler'
import { SmoothCursor } from '@/components/ui/smooth-cursor'
import { DotPattern } from '@/components/ui/dot-pattern'
import { Particles } from '@/components/ui/particles'
import { RippleButton } from '@/components/ui/ripple-button'
import { BorderBeam } from '@/components/ui/border-beam'
import { AnimatedShinyText } from '@/components/ui/animated-shiny-text'
import { NumberTicker } from '@/components/ui/number-ticker'
import { Tree } from '@/components/ui/file-tree'
import { MagicCard } from '@/components/ui/magic-card'
import { AnimatedBeam } from '@/components/ui/animated-beam'
import { ProgressiveBlur } from '@/components/ui/progressive-blur'
import { Highlighter } from '@/components/ui/highlighter'
import { Dither } from '@/components/ui/dither'
import { ShimmerButton } from '@/components/ui/shimmer-button'
import { AnimatedList } from '@/components/ui/animated-list'
import { BlurFade } from '@/components/ui/blur-fade'
import { DiaTextReveal } from '@/components/ui/dia-text-reveal'
import { TypingAnimation } from '@/components/ui/typing-animation'
import { Terminal } from '@/components/ui/terminal'
import { request, secureLink } from './api'

const Analyzer = lazy(() => import('./Analyzer'))
const PdfPage = lazy(() => import('./PdfPage'))
const SESSION = 'evidencelens-session'
document.documentElement.classList.toggle('dark',
  (localStorage.getItem('theme') || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')) === 'dark')


function readSession() {
  try {
    const session = JSON.parse(sessionStorage.getItem(SESSION))
    return session?.expires > Date.now() ? session : null
  } catch {
    return null
  }
}

function useMedia(query) {
  const [matches, setMatches] = useState(() => matchMedia(query).matches)
  useEffect(() => {
    const media = matchMedia(query)
    const change = () => setMatches(media.matches)
    change()
    media.addEventListener('change', change)
    return () => media.removeEventListener('change', change)
  }, [query])
  return matches
}

function Drawer({ compact, open, onClose, side, label, children }) {
  const ref = useRef(null)
  useEffect(() => {
    const dialog = ref.current
    if (dialog && open && !dialog.open) dialog.showModal()
    if (dialog && !open && dialog.open) dialog.close()
  }, [compact, open])
  if (!compact) return children
  return <dialog aria-label={label} ref={ref} className={'side-dialog ' + side} onClose={onClose}>
    <button className="icon-button drawer-dismiss" type="button" aria-label={'Close ' + label} onClick={onClose}><X size={18} /></button>
    {children}
  </dialog>
}

function Brand() {
  return <div className="brand"><span className="brand-icon"><ScanLine size={22} /></span><span>Evidence<span>Lens</span></span></div>
}

function Auth({ onSession, notice, appearance }) {
  const [create, setCreate] = useState(location.pathname.replace(/\/+$/, '') === '/signup')
  const [busy, setBusy] = useState(false)
  const inFlight = useRef(false)
  const [username, setUsername] = useState('')
  const [error, setError] = useState('')

  async function submit(event) {
    event.preventDefault()
    if (inFlight.current) return
    inFlight.current = true
    setBusy(true)
    setError('')
    const values = new FormData(event.currentTarget)
    const body = { username: values.get('username').trim(), password: values.get('password') }
    let accountCreated = false
    try {
      if (create) {
        await request('/signup', { body })
        accountCreated = true
      }
      const result = await request('/login', { body })
      if (!result.access_token || !Number.isFinite(result.expires_in) || result.expires_in <= 0) {
        throw new Error('The server did not return a valid sign-in session.')
      }
      const session = { token: result.access_token, username: body.username.toLowerCase(), expires: Date.now() + result.expires_in * 1000 }
      sessionStorage.setItem(SESSION, JSON.stringify(session))
      onSession(session)
    } catch (failure) {
      if (accountCreated) {
        history.replaceState(null, '', '/login')
        setUsername(body.username)
        setCreate(false)
        setError('Your account was created. Sign in with the same username and password. ' + failure.message)
      } else {
        setError(failure.message)
      }
    } finally {
      inFlight.current = false
      setBusy(false)
    }
  }

  return (
    <main className="auth-shell"><div className="auth-visual" aria-hidden="true"><Dither speed={0} colors={["#2443A8", "#F6F7F9"]} className="absolute inset-0 opacity-20" /><p>Follow each claim back to its source.</p></div>
      <div className="workspace-actions"><Brand />{appearance}</div>
      <section className="auth-card">
        <div className="auth-art"><FileText size={30} strokeWidth={1.6} /><span><Search size={15} /></span></div>
        <h1>{create ? 'Create an account' : 'Welcome back'}</h1>
        <p>{create ? 'Set up your local document workspace.' : 'Sign in to ask questions about your PDFs.'}</p>
        <form onSubmit={submit} key={String(create)}>
          <label>Username<input name="username" defaultValue={username} autoComplete="username" placeholder="Your username" required minLength={3} maxLength={40} pattern="[A-Za-z0-9_.\-]+" title="Letters, numbers, underscores, dots, and hyphens" /></label>
          <label>Password<input name="password" type="password" autoComplete={create ? 'new-password' : 'current-password'} placeholder={create ? 'At least 8 characters' : 'Your password'} required minLength={8} maxLength={128} /></label>
          {(error || notice) && <p className="error" role="alert">{error || notice}</p>}
          <button className="primary auth-submit" disabled={busy}>{busy ? <LoaderCircle className="animate-spin" size={17} /> : <>{create ? 'Create account' : 'Sign in'}<ArrowRight size={17} /></>}</button>
        </form>
        <p className="auth-switch">{create ? 'Already have an account?' : 'New to EvidenceLens?'} <button type="button" disabled={busy} onClick={() => { history.replaceState(null, '', create ? '/login' : '/signup'); setCreate(!create); setError('') }}>{create ? 'Sign in' : 'Create an account'}</button></p>
      </section>
    </main>
  )
}

function Empty({ hasDocument, onUpload, onPrompt }) {
  const reduced = useMedia('(prefers-reduced-motion: reduce)')

  return <div className="empty-state"><DotPattern className="pointer-events-none opacity-20" />{!reduced && <Particles className="pointer-events-none absolute inset-0 opacity-20" quantity={40} color="#8290ad" />}<div className="empty-content">
    <div className="illustration" aria-hidden="true"><div className="paper-back" /><div className="paper-front"><i /><i /><i /><i /></div><div className="illustration-search"><Search size={30} strokeWidth={1.7} /></div><span className="sparkle">✦</span></div>
    <h1>{hasDocument ? 'Your PDF is ready' : 'Ask your documents'}</h1>
    {!reduced && <p aria-hidden="true"><DiaTextReveal text={['Verify claims against PDFs', 'Trace citations to exact pages', 'Audit source passages']} repeat fixedWidth repeatDelay={2} duration={.25} /></p>}
    <p>{hasDocument ? 'Ask a question below. EvidenceLens will show the passages behind its answer.' : 'Find answers in your PDFs and see exactly where they came from.'}</p>
    {hasDocument && <div className="question-starters" aria-label="Suggested questions">
      <span>Try asking</span>
      {['What are the main points?', 'How does the document describe its method?'].map((prompt) =>
        <MagicCard key={prompt} gradientColor="var(--accent)" gradientOpacity={.08} gradientFrom="var(--border)" gradientTo="var(--border)">
          <button type="button" onClick={() => onPrompt(prompt)}>{prompt}<ArrowRight size={15} /></button>
        </MagicCard>)}
    </div>}
    {!hasDocument && <>
      <ol className="steps">
        {[[UploadCloud, 'Upload a PDF'], [MessageCircle, 'Ask a question'], [BookOpen, 'Click citations to verify']].map(([Icon, label], index) =>
          <li key={label}><Icon size={19} /><span>{index + 1}. {label}</span></li>)}
      </ol>
      <button className="primary mx-auto" onClick={onUpload}><Plus size={18} /> Upload PDF</button>
    </>}
  </div></div>
}

function Answer({ entry, active, pickCitation, showExternal, onRetry }) {
  const reduced = useMedia('(prefers-reduced-motion: reduce)')
  const data = entry.response
  const answered = data?.status === 'answered'
  const hasExternal = !!data?.external_verification?.length
  const hasPdf = !!data?.citations?.length
  const verdict = data?.status === 'partial' ? 'Partial Answer'
    : data?.status === 'provider_unavailable' ? 'External Sources Unavailable'
      : answered ? (hasExternal ? (hasPdf ? 'PDF and External Answer' : 'Externally Sourced Answer')
        : 'Verified Answer') : 'Not Enough Evidence'
  return <article className="exchange">
    <div className="question-bubble">{entry.question}</div>
    <div className="answer-card">
      {entry.pending ? <div role="status" className="pending"><LoaderCircle size={17} className="animate-spin" /> <AnimatedShinyText>Reading your document…</AnimatedShinyText></div>
        : entry.error ? <div><p className="error" role="alert">{entry.error}</p><button type="button" className="citation-pill" onClick={() => onRetry(entry.question)}>Retry</button></div>
        : <>
          <span className={`badge ${answered ? 'success' : 'warning'}`}>{answered ? <Check size={13} /> : <CircleHelp size={13} />}<span className="sr-only">{verdict}</span>
          <span aria-hidden="true">{reduced ? verdict :
            <TypingAnimation className="verdict-text" duration={10} showCursor={false}>{verdict}</TypingAnimation>}</span></span>
          <BlurFade duration={reduced ? 0 : .2} offset={0}><p className="answer-text" data-native-cursor>{data.answer.replace(/\s*\[p\.\s*\d+\]/g, '')}</p></BlurFade>
          {data.citations.length > 0 && <div className="citation-list" aria-label="Page citations"><span className="citation-count">{reduced ? new Set(data.citations.map(cite => cite.chunk_index)).size : <NumberTicker value={new Set(data.citations.map(cite => cite.chunk_index)).size} />} cited chunks</span>{data.citations.map((cite, index) =>
            <button key={index} className="citation-pill" aria-pressed={active?.entry.id === entry.id && active?.cite === cite} title={cite.text} onClick={(event) => pickCitation(entry, cite, event.currentTarget)}><BookOpen size={14} /> Page {cite.page}</button>)}</div>}
          {!!data.external_verification?.length && <button type="button" className="answer-external" onClick={(event) => showExternal(entry, event.currentTarget)}><Link2 size={15} /> View external verification <ArrowRight size={14} /></button>}
          {data.status === 'partial' && <ul className="hint" aria-label="Unanswered questions">{data.unanswered_questions.map(question => <li key={question}>{question}</li>)}</ul>}
          {data.retrieval_modes?.includes('lexical_fallback') && <p className="hint">Vector search was unavailable. Used keyword retrieval.</p>}
          {data.external_notes?.map(note => <p className="hint" key={note}>{note}</p>)}
          <details className="verification-details">
            <summary><ShieldCheck size={15} /> How this was verified <ChevronDown size={15} /></summary>
            <ul>
              <li>EvidenceLens searched the uploaded PDF for relevant passages.</li>
              {hasPdf && <li>Cited PDF excerpts match the uploaded document.</li>}
              {hasExternal && <li>External claims and their exact source excerpts appear in the separate panel.</li>}
              {!hasPdf && !hasExternal && <li>No citation was found that supports an answer.</li>}
            </ul>
          </details>
        </>}
    </div>
  </article>
}

function MarkedPassage({ passage, quote }) {
  const reduced = useMedia('(prefers-reduced-motion: reduce)')
  if (!passage || !quote) return <>{passage || quote}<p className="hint">Exact passage match unavailable.</p></>
  const start = passage.indexOf(quote)
  if (start < 0) return <>{passage}<p className="hint">Exact passage match unavailable.</p></>
  return <>{passage.slice(0, start)}<mark>{passage.slice(start, start + quote.length)}</mark>{passage.slice(start + quote.length)}</>
}

const verdicts = { supported: 'Supported', contradicted: 'Contradicted', insufficient_evidence: 'Insufficient evidence' }

function Evidence({ active, externalEntry, doc, latest, onClose, drawer, panel, onPanel }) {
  const response = (panel === 'external' ? externalEntry?.response : active?.entry.response) || latest?.response
  const verification = response?.external_verification
  const citation = active?.cite
  const excerpt = useRef(null)
  const [magnify, setMagnify] = useState(false)
  const [beam, setBeam] = useState(false)
  const reduced = useMedia('(prefers-reduced-motion: reduce)')
  useEffect(() => {
    setBeam(Boolean(citation) && !reduced)
    const timer = setTimeout(() => setBeam(false), 2000)
    return () => clearTimeout(timer)
  }, [citation, reduced])
  const passage = citation && doc && <MarkedPassage passage={doc.chunks[citation.chunk_index]} quote={citation.quote} />

  useEffect(() => {
    const container = excerpt.current
    const highlight = container?.querySelector('mark')
    if (highlight) {
      container.scrollTop += Math.max(0, highlight.getBoundingClientRect().top
        - container.getBoundingClientRect().top - container.clientHeight / 2)
    }
  }, [citation, panel])
  return <aside className="evidence-panel" aria-label="Evidence and verification" ref={drawer}>
    {!citation && <ProgressiveBlur height="40px" position="bottom" blurLevels={[.25,.5,1,1.5]} />}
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
      {citation && doc ? <div className="evidence-content relative">{beam && <BorderBeam duration={2} colorFrom="var(--accent)" colorTo="var(--border)" />}
        <div className="page-caption"><FileText size={14} /><span>{doc.filename}</span><b>Page {citation.page}</b></div>
        <button type="button" className="citation-pill magnify-toggle" aria-pressed={magnify} onClick={() => setMagnify(!magnify)}>Magnify</button><blockquote ref={excerpt} data-native-cursor>{passage}</blockquote>
        <details className="pdf-details" data-native-cursor open>
          <summary>View page {citation.page} <ChevronDown size={15} /></summary>
          <Suspense fallback={<p className="hint">Loading PDF viewer…</p>}>
            {doc.file ? <PdfPage key={doc.id} file={doc.file} page={citation.page} quote={citation.quote} magnify={magnify} /> : <p className="hint">PDF preview pending. The original excerpt is shown below.</p>}
          </Suspense>
        </details>
      </div> : <div className="evidence-empty"><span><FileText size={22} strokeWidth={1.5} /></span><strong>No citation selected</strong><p>Click a page citation in an answer to see the exact passage.</p></div>}
    </section>
    <section className="external-panel" aria-labelledby="external-heading" hidden={panel !== 'external'}>
      <header className="panel-heading"><div className="panel-icon external-icon"><Link2 size={17} /></div><div><h2 id="external-heading">External verification</h2><p>Sources outside this PDF</p></div></header>
      {!verification?.length ? <p className="hint external-hint">Turn on “Check external sources” when you ask a question to see independent sources here.</p>
        : <div className="external-results">{verification.map((item) => <article key={item.claim_index}>
          <span className={`badge ${item.status === 'supported' ? 'success' : item.status === 'contradicted' ? 'conflict' : 'warning'}`}>{item.status === 'supported' ? <Check size={13} /> : item.status === 'contradicted' ? <X size={13} /> : <CircleHelp size={13} />}
            {verdicts[item.status] || item.status}</span>
          <h3>{item.claim}</h3><p className="hint">{item.reason}</p>
          {item.sources.map((source, i) => {
            const href = secureLink(source.url)
            return <details className="source-item" key={i}><summary>{source.provider} · {verdicts[source.relationship]} <ChevronDown size={14} /></summary>
              {href ? <a href={href} target="_blank" rel="noopener noreferrer">{source.title} <ExternalLink size={13} /></a> : <strong>{source.title}</strong>}
              {source.published_date && <p className="hint">Published {source.published_date}</p>}
              <blockquote>{source.excerpt}</blockquote>
            </details>
          })}
        </article>)}</div>}
    </section>
  </aside>
}

function currentModule() {
  return location.hash === '#analyzer' ? 'analyzer' : 'documents'
}

function Workspace({ session, onLogout, appearance }) {
  const compact = useMedia('(max-width: 1023px)')
  const reduced = useMedia('(prefers-reduced-motion: reduce)')
  const [side, setSide] = useState(null)
  const [activity, setActivity] = useState([])
  const askLock = useRef(false)
  const SubmitButton = reduced ? 'button' : RippleButton
  function log(message) {
    setActivity((items) => [...items.slice(-19), { id: crypto.randomUUID(), message }])
  }
  const workspace = useRef(null)
  const input = useRef(null)
  const stream = useRef(null)
  const composerInput = useRef(null)
  const evidenceTrigger = useRef(null)
  const drawer = useRef(null)
  const controller = useRef(new AbortController())
  const busyUploads = useRef(false)
  const [mode, setMode] = useState(currentModule)
  const [visitedAnalyzer, setVisitedAnalyzer] = useState(mode === 'analyzer')
  const [docs, setDocs] = useState([])
  const [loadingDocs, setLoadingDocs] = useState(true)
  const [selected, setSelected] = useState(null)
  const [history, setHistory] = useState({})
  const [question, setQuestion] = useState('')
  const [external, setExternal] = useState(false)
  const [uploading, setUploading] = useState(false)
  const lastUpload = useRef(null)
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

  useEffect(() => {
    function syncModule() {
      const next = currentModule()
      setMode(next)
      if (next === 'analyzer') setVisitedAnalyzer(true)
    }
    window.addEventListener('hashchange', syncModule)
    return () => window.removeEventListener('hashchange', syncModule)
  }, [])

  useEffect(() => {
    const signal = controller.current.signal
    request('/documents', { token: session.token, signal }).then((items) => {
      setDocs((current) => [...items.filter((item) => !current.some((doc) => doc.id === item.id)), ...current])
      setSelected((id) => id ?? items.at(-1)?.id ?? null)
    }).catch((failure) => {
      if (failure.name === 'AbortError') return
      if (failure.status === 401) onLogout('Your session expired. Please sign in again.')
      else setError(failure.message)
    }).finally(() => { if (!signal.aborted) setLoadingDocs(false) })
  }, [session.token, onLogout])

  function switchModule(next) {
    setMode(next)
    if (next === 'analyzer') setVisitedAnalyzer(true)
    location.hash = next
  }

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
    lastUpload.current = file
    setUploading(true)
    log('Upload requested: ' + file.name)
    try {
      const body = new FormData()
      body.append('file', file)
      const result = await request('/upload', { body, token: session.token, signal: controller.current.signal })
      setDocs((items) => [...items, { ...result, file }])
      select(result.id)
      log('Uploaded ' + result.filename)
      setSide(null)
    } catch (failure) {
      if (failure.name !== 'AbortError' && !handleFailure(failure)) setError(failure.message)
    } finally {
      busyUploads.current = false
      setUploading(false)
    }
  }

  function revealEvidence(trigger) {
    evidenceTrigger.current = trigger
    if (compact) setSide('evidence')
  }

  async function pickCitation(entry, cite, trigger) {
    setActive({ entry, cite })
    setExternalEntry(entry)
    setPanel('pdf')
    revealEvidence(trigger)
    if (doc.file) return
    try {
      const file = await request('/documents/' + doc.id + '/pdf', {
        token: session.token, signal: controller.current.signal, responseType: 'blob',
      })
      setDocs((items) => items.map((item) => item.id === doc.id ? { ...item, file } : item))
    } catch (failure) {
      if (failure.name !== 'AbortError' && !handleFailure(failure)) setError(failure.message)
    }
  }

  function showExternal(entry, trigger) {
    setExternalEntry(entry)
    setPanel('external')
    revealEvidence(trigger)
  }

  function closeEvidence() {
    setSide(null)
    setActive(null)
    setExternalEntry(null)
    setPanel('pdf')
    evidenceTrigger.current?.focus()
    evidenceTrigger.current = null
  }

  async function ask(event, retry) {
    event?.preventDefault()
    const value = (retry ?? question).trim()
    if (!doc || value.length < 3 || pending || askLock.current) return
    askLock.current = true
    log('Verification requested')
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
        body: { question: value, document_id: doc.id, chunks: doc.chunks, chunk_pages: doc.chunk_pages, verify_external: external },
        token: session.token, signal: controller.current.signal,
      })
      finish({ response })
      log('Verification returned ' + response.status.replaceAll('_', ' '))
    } catch (failure) {
      if (failure.name !== 'AbortError' && !handleFailure(failure)) finish({ error: failure.message })
    } finally {
      askLock.current = false
    }
  }

  return <>
    <header className="topbar"><Brand />
      <nav className="workspace-nav" aria-label="EvidenceLens modules">
        <button aria-pressed={mode === 'documents'} onClick={() => switchModule('documents')}>Document Intelligence</button>
        <button aria-pressed={mode === 'analyzer'} onClick={() => switchModule('analyzer')}>Hallucination Analyzer</button>
      </nav>
      {appearance}
    </header>
    <div hidden={mode !== 'documents'}>
      <div className="drawer-tools"><button type="button" onClick={() => setSide('documents')}>Documents</button><button type="button" onClick={() => setSide('evidence')}>Source evidence</button></div>
      <div className="workspace relative" ref={workspace}>
      <Drawer compact={compact} open={side === 'documents'} onClose={() => setSide(null)} side="documents-dialog" label="Documents">
      <aside className="document-sidebar" aria-label="Documents">
        <div className="sidebar-top">
          <div className="sidebar-heading"><Files size={17} /><h2>Documents</h2>{docs.length > 0 && <span>{docs.length}</span>}</div>
          <input type="file" ref={input} accept=".pdf,application/pdf" hidden onChange={(e) => { upload(e.target.files[0]); e.target.value = '' }} />
          <ShimmerButton borderRadius="8px" background="var(--accent-light)" shimmerColor="var(--border)" className={`upload-button ${drop ? 'dropping' : ''}`} disabled={uploading} onClick={() => input.current.click()} onDragOver={(e) => { e.preventDefault(); setDrop(true) }} onDragLeave={() => setDrop(false)} onDrop={(e) => { e.preventDefault(); setDrop(false); upload(e.dataTransfer.files[0]) }}>
            {uploading ? <LoaderCircle size={18} className="animate-spin" /> : <Plus size={19} />}<span>{uploading ? 'Uploading…' : 'Upload PDF'}</span>
          </ShimmerButton>
          {error ? <div><p className="error" role="alert">{error}</p>{lastUpload.current && <button type="button" className="citation-pill" onClick={() => upload(lastUpload.current)}>Retry upload</button>}</div> : <p className="hint drop-hint">{loadingDocs ? 'Loading saved PDFs…' : 'or drag and drop a PDF'}</p>}
          <nav className="document-list" aria-label="Uploaded PDFs">
            {docs.map((item) => <button key={item.id} onClick={() => { select(item.id); setSide(null) }} aria-current={item.id === selected ? 'true' : undefined} className={item.id === selected ? 'selected' : ''}>
              <span className="file-icon"><FileText size={17} /></span><span className="doc-name"><strong title={item.filename}>{item.filename}</strong><small>{item.pages} {item.pages === 1 ? 'page' : 'pages'}</small></span>
            </button>)}
          </nav>
          {doc && <MagicCard gradientOpacity={.08} gradientColor="var(--accent)" gradientFrom="var(--border)" gradientTo="var(--border)"><details className="page-tree"><summary>Pages and chunks</summary>
            <Tree elements={Array.from({ length: doc.pages }, (_, i) => ({
              id: String(i + 1), name: 'Page ' + (i + 1),
              children: doc.chunk_pages.flatMap((page, index) => page === i + 1 ? [
                { id: String(index), name: 'Chunk ' + (index + 1), title: doc.chunks[index] }
              ] : []),
            }))} />
          </details></MagicCard>}
        </div>
        <details className="activity-log"><summary>Activity log</summary>
          <Terminal className="activity-terminal" startOnView={false} sequence={false}>{reduced ? <ul>{activity.map(item => <li key={item.id}>{item.message}</li>)}</ul> :
            <AnimatedList delay={180}>{activity.map(item => <div key={item.id}>{item.message}</div>)}</AnimatedList>}</Terminal>
        </details>
        <div className="profile"><span className="avatar">{session.username.slice(0, 2).toUpperCase()}</span><strong title={session.username}>{session.username}</strong><button className="icon-button" onClick={() => onLogout()} aria-label="Sign out" title="Sign out"><LogOut size={17} /></button></div>
      </aside></Drawer>
      <main className="question-panel">
        <header className="question-header"><div className="panel-icon"><MessageCircle size={17} /></div><div><h2>Document Q&amp;A</h2><p title={doc?.filename}>{doc?.filename || 'Upload a PDF to begin'}</p></div></header>
        <div className={`stream ${entries.length ? '' : 'stream-empty'}`} ref={stream} aria-live="polite">
          {entries.length ? entries.map((entry) => <Answer key={entry.id} entry={entry} active={panel === "pdf" ? active : null} pickCitation={pickCitation} showExternal={showExternal} onRetry={(value) => ask(null, value)} />)
            : <Empty hasDocument={Boolean(doc)} onUpload={() => compact ? setSide('documents') : input.current?.click()} onPrompt={(prompt) => { setQuestion(prompt); composerInput.current?.focus() }} />}
        </div>
        <form className="composer" onSubmit={ask}>
          <div className="composer-box relative">{pending && !reduced && <BorderBeam colorFrom="var(--accent)" colorTo="var(--border)" />}<label className="sr-only" htmlFor="question">Ask about your document</label>
            <input ref={composerInput} id="question" data-native-cursor type="text" maxLength={2000} placeholder="Ask a question about your document..." value={question} onKeyDown={(event) => { if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); event.currentTarget.form.requestSubmit() } }} onChange={(e) => setQuestion(e.target.value)} disabled={!doc} />
            <SubmitButton type="submit" className="primary send" {...(!reduced && { duration: '200ms' })} disabled={!doc || question.trim().length < 3 || pending}>Verify</SubmitButton></div>
          <label className="external-toggle"><input type="checkbox" checked={external} onChange={(e) => setExternal(e.target.checked)} disabled={!doc} /> Check external sources</label>
        </form>
      </main>
      {!compact && !reduced && active && panel === 'pdf' && <AnimatedBeam key={active.cite.chunk_index} containerRef={workspace}
        fromRef={evidenceTrigger} toRef={drawer} repeat={0} duration={.2} pathOpacity={.12}
        pathColor="var(--accent)" gradientStartColor="var(--accent)" gradientStopColor="var(--accent)" />}
      <Drawer compact={compact} open={side === 'evidence'} onClose={() => setSide(null)} side="evidence-dialog" label="Source evidence"><Evidence active={active} externalEntry={externalEntry} doc={doc} latest={latest} onClose={closeEvidence} drawer={drawer} panel={panel} onPanel={setPanel} /></Drawer>
    </div></div>
    {visitedAnalyzer && <div hidden={mode !== 'analyzer'}><Suspense fallback={<p role="status">Loading analyzer…</p>}>
      <Analyzer docs={docs} token={session.token} onUpload={() => { switchModule('documents'); if (compact) setSide('documents'); else input.current?.click() }}
        onExpired={() => onLogout('Your session expired. Please sign in again.')} />
    </Suspense></div>}
  </>
}

function App() {
  const [session, setSession] = useState(readSession)
  const [cursor, setCursor] = useState(() => localStorage.getItem('el-cursor') !== 'off')
  const reduced = useMedia('(prefers-reduced-motion: reduce)')
  const fine = useMedia('(hover: hover) and (pointer: fine) and (prefers-reduced-motion: no-preference)')
  const appearance = <div className="appearance">
    <AnimatedThemeToggler duration={reduced ? 0 : 200} aria-label="Toggle color theme" />
    {fine && <button type="button" aria-label="Custom cursor" aria-pressed={cursor} onClick={() => {
      localStorage.setItem('el-cursor', cursor ? 'off' : 'on')
      setCursor(!cursor)
    }}><span aria-hidden="true">↖</span></button>}
  </div>
  const [notice, setNotice] = useState('')
  function logout(message = '') {
    sessionStorage.removeItem(SESSION)
    setNotice(message)
    history.replaceState(null, '', '/login')
    setSession(null)
  }
  return <>
    {fine && cursor && <SmoothCursor cursor={<svg width="16" height="20" viewBox="0 0 16 20" aria-hidden="true"><path d="M1 1L14 12H8L5 18Z" fill="var(--accent)" stroke="var(--surface)" /></svg>} />}
    {session ? <Workspace session={session} onLogout={logout} appearance={appearance} /> : <Auth appearance={appearance} notice={notice} onSession={(value) => { history.replaceState(null, '', '/' + location.hash); setNotice(''); setSession(value) }} />}
  </>
}

createRoot(document.getElementById('root')).render(<App />)
