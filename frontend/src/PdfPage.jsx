import { useEffect, useRef, useState } from 'react'
import { getDocument, GlobalWorkerOptions, TextLayer } from 'pdfjs-dist'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import 'pdfjs-dist/web/pdf_viewer.css'

GlobalWorkerOptions.workerSrc = worker

function normalized(value) {
  return value.normalize('NFKC').toLowerCase().replace(/[\s\u00ad]/g, '')
}

export default function PdfPage({ file, page, quote }) {
  const frame = useRef(null)
  const canvas = useRef(null)
  const textLayer = useRef(null)
  const [width, setWidth] = useState(280)
  const [pdf, setPdf] = useState(null)
  const [status, setStatus] = useState('loading')

  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)))
    observer.observe(frame.current)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    let active = true
    let task
    file.arrayBuffer().then((data) => {
      if (!active) return
      task = getDocument({ data, useSystemFonts: true })
      return task.promise
    }).then((doc) => {
      if (active && doc) setPdf(doc)
    }).catch(() => { if (active) setStatus('failed') })
    return () => {
      active = false
      task?.destroy().catch(() => {})
    }
  }, [file])

  useEffect(() => {
    if (!pdf || !width) return
    let active = true
    let rendering
    let layer
    const target = canvas.current
    const overlay = textLayer.current

    async function render() {
      setStatus('loading')
      const source = await pdf.getPage(page)
      if (!active) return
      const view = source.getViewport({ scale: 1 })
      const viewport = source.getViewport({ scale: width / view.width })
      const ratio = window.devicePixelRatio || 1
      target.width = Math.ceil(viewport.width * ratio)
      target.height = Math.ceil(viewport.height * ratio)
      target.style.height = `${viewport.height}px`
      overlay.replaceChildren()
      overlay.style.setProperty('--scale-factor', viewport.scale)
      rendering = source.render({
        canvas: target,
        viewport,
        transform: ratio === 1 ? null : [ratio, 0, 0, ratio, 0, 0],
      })
      const content = await source.getTextContent()
      if (!active) return
      layer = new TextLayer({ textContentSource: content, container: overlay, viewport })
      await Promise.all([rendering.promise, layer.render()])
      if (!active) return
      const runs = content.items.filter((item) => 'str' in item)
      const lookup = runs.map(({ str }) => normalized(str))
      const needle = normalized(quote)
      const start = needle ? lookup.join('').indexOf(needle) : -1
      if (start >= 0) {
        let offset = 0
        lookup.forEach((run, i) => {
          if (run.length && offset < start + needle.length && offset + run.length > start) {
            layer.textDivs[i]?.classList.add('pdf-match')
          }
          offset += run.length
        })
      }
      setStatus(start >= 0 ? 'matched' : 'unmatched')
    }
    render().catch(() => { if (active) setStatus('failed') })
    return () => {
      active = false
      layer?.cancel()
      rendering?.cancel()
    }
  }, [pdf, width, page, quote])

  return (
    <div>
      <div className="page-preview" ref={frame} aria-label={`PDF page ${page}`} hidden={status === 'failed'}>
        <canvas ref={canvas} aria-hidden="true" />
        <div className="textLayer" ref={textLayer} />
        {status === 'loading' && <p className="preview-loading">Loading page…</p>}
      </div>
      {status === 'unmatched' && <p className="hint mt-2">The exact quote is highlighted above. This PDF’s text layer could not align it on the page.</p>}
      {status === 'failed' && <p className="hint">Page preview unavailable. You can still read the exact quote above.</p>}
    </div>
  )
}
