import { Check, CircleHelp, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { ChartNoAxesColumn, ChevronDown, ExternalLink, FileText, LoaderCircle, ScanText } from 'lucide-react'
import { request, secureLink } from './api'
import './analyzer.css'

const labels = { supported: 'Supported', contradicted: 'Contradicted', insufficient_evidence: 'Unverified' }

const conclusionLabels = {
  detected: 'Hallucination detected',
  not_detected: 'No hallucination detected',
  inconclusive: 'Inconclusive',
  not_applicable: 'Not applicable',
}

function HighlightedContent({ report }) {
  const chars = Array.from(report.content)
  const points = [...new Set([0, chars.length, ...report.claims.flatMap(({ span }) => [span.start, span.end])])]
    .sort((a, b) => a - b)
  return <p className="analysis-original">{points.slice(0, -1).map((start, index) => {
    const end = points[index + 1]
    const text = chars.slice(start, end).join('')
    const statuses = [...new Set(report.claims
      .filter(({ span }) => span.start < end && span.end > start).map((claim) => claim.verdict))]
    return statuses.length
      ? <mark key={start} className={statuses.length > 1 ? 'mixed' : statuses[0]} title={statuses.map((status) => labels[status]).join(', ')}>{text}</mark>
      : <span key={start}>{text}</span>
  })}</p>
}

function ClaimDetail({ claim }) {
  return <details className="analysis-claim">
    <summary><span className={`analysis-label ${claim.verdict}`}>{claim.verdict === 'supported' ? <Check size={13} /> : claim.verdict === 'contradicted' ? <X size={13} /> : <CircleHelp size={13} />}
      {labels[claim.verdict]}</span><strong>{claim.text}</strong><ChevronDown size={16} /></summary>
    <p>{claim.explanation}</p>
    <h4>Document evidence</h4>
    {claim.document_evidence.length ? claim.document_evidence.map((source, index) => <blockquote key={index}>
      <strong>{source.document} · Page {source.page} · {labels[source.relationship]}</strong>
      <p>{source.quote}</p>
    </blockquote>) : <p className="hint">No deciding passage.</p>}
    {claim.external_verification && <>
      <h4>External evidence</h4><p>{claim.external_verification.reason}</p>
      {claim.external_verification.sources.map((source, index) => {
        const url = secureLink(source.url)
        return <blockquote key={index}>
          <strong>{source.provider} · {labels[source.relationship]}</strong>
          {url ? <a href={url} target="_blank" rel="noopener noreferrer">{source.title} <ExternalLink size={12} /></a> : <p>{source.title}</p>}
          <p>{source.excerpt}</p>
        </blockquote>
      })}
    </>}
  </details>
}

export default function Analyzer({ docs, token, onUpload, onExpired }) {
  const [content, setContent] = useState('')
  const [selected, setSelected] = useState([])
  const [external, setExternal] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [report, setReport] = useState(null)
  const active = useRef(null)
  useEffect(() => () => active.current?.abort(), [])

  async function submit(event) {
    event.preventDefault()
    if (!content.trim() || pending) return
    const controller = new AbortController()
    active.current = controller
    setPending(true)
    setError('')
    setReport(null)
    try {
      const documents = docs.filter((doc) => selected.includes(doc.id))
        .map((doc) => ({ document_id: doc.id, name: doc.filename, chunks: doc.chunks, chunk_pages: doc.chunk_pages }))
      setReport(await request('/analyze', {
        body: { content, documents, verify_external: external }, token, signal: controller.signal,
      }))
    } catch (failure) {
      if (failure.status === 401) onExpired()
      else if (failure.name !== 'AbortError') setError(failure.message)
    } finally {
      setPending(false)
    }
  }

  const summary = report?.summary
  const rates = summary ? [
    ['supported', summary.supported], ['contradicted', summary.contradicted], ['insufficient_evidence', summary.unverified],
  ] : []
  const supportedEnd = summary?.supported.count / summary?.total_factual_claims * 100
  const contradictedEnd = (summary?.supported.count + summary?.contradicted.count) / summary?.total_factual_claims * 100
  return <main className="analysis-shell">
    <header className="analysis-heading"><span className="panel-icon"><ScanText size={20} /></span><div>
      <h1>Hallucination Analyzer</h1><p>Check the factual claims in an AI-generated answer against your sources.</p>
    </div></header>
    <div className="analysis-layout">
      <form className="analysis-card analysis-editor" onSubmit={submit}>
        <label htmlFor="analysis-text">Content to check</label>
        <textarea id="analysis-text" value={content} onChange={(event) => setContent(event.target.value)} maxLength={6000}
          placeholder="Paste an AI-generated answer or article…" required />
        <small>{content.length.toLocaleString()} / 6,000 characters</small>
        <fieldset><legend>Reference PDFs</legend>
          {docs.length ? docs.map((doc) => <label key={doc.id}>
            <input type="checkbox" checked={selected.includes(doc.id)}
              disabled={selected.length >= 8 && !selected.includes(doc.id)}
              onChange={(event) => setSelected((old) => event.target.checked ? [...old, doc.id] : old.filter((id) => id !== doc.id))} />
            <FileText size={15} /> {doc.filename}
          </label>) : <button type="button" className="citation-pill" onClick={onUpload}>Upload a reference PDF</button>}
        </fieldset>
        <label className="analysis-toggle"><input type="checkbox" checked={external} onChange={(event) => setExternal(event.target.checked)} /> Check external sources</label>
        {external && <p className="hint">Extracted claims are sent to public search providers.</p>}
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={!content.trim() || pending}>{pending ? <LoaderCircle size={16} className="animate-spin" /> : <ScanText size={16} />}{pending ? 'Analyzing…' : 'Analyze content'}</button>
      </form>
      <section className="analysis-card analysis-results" aria-live="polite">
        <h2><ChartNoAxesColumn size={19} /> Analysis report</h2>
        {pending ? <p className="hint">Extracting claims and checking evidence. Longer texts may take a few minutes.</p> : !report ? <p className="hint">Your claim breakdown and citations will appear here.</p> : <>
          <p className="hint">{summary.total_factual_claims} factual claims · {summary.nonfactual_count} non-factual statements excluded · {(report.processing_ms / 1000).toFixed(1)} s</p>
          {report.conclusion && <section className="analysis-conclusion">
            <h3>Overall conclusion</h3>
            <strong>{conclusionLabels[report.conclusion.verdict]}</strong>
            <p className="hint">This conclusion covers the extracted claims and available evidence.</p>
            {!report.conclusion.extraction_complete && <p className="hint">Some of the input may have been missed during claim extraction.</p>}
          </section>}
          <div className="analysis-overview">
            {!!summary.total_factual_claims && <div className="analysis-chart" role="img"
              aria-label={rates.map(([status, rate]) => labels[status] + ' ' + rate.percentage + '%').join(', ')}
              style={{ background: 'conic-gradient(#309667 0 ' + supportedEnd + '%, #c34a59 ' + supportedEnd + '% ' + contradictedEnd + '%, #d18a29 ' + contradictedEnd + '% 100%)' }} />}
            <dl className="analysis-rates">{rates.map(([status, rate]) => <div key={status} className={status}>
              <dt>{labels[status]}</dt><dd>{rate.percentage}% <small>({rate.count})</small></dd>
            </div>)}</dl>
          </div>
          <p className="hint">The contradicted claim rate measures conflicts with checked evidence. Unverified claims remain unresolved.</p>
          <h3>Original content</h3><HighlightedContent report={report} />
          <h3>Claim-by-claim evidence</h3>
          {report.claims.length ? report.claims.map((claim, index) => <ClaimDetail key={index} claim={claim} />) : <p className="hint">No factual claims were extracted.</p>}
          {!!report.excluded.length && <details className="analysis-claim"><summary>Non-factual statements <ChevronDown size={16} /></summary>
            <ul>{report.excluded.map((item) => <li key={item.start}>{item.text}</li>)}</ul></details>}
        </>}
      </section>
    </div>
  </main>
}
