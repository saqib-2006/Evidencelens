import { useEffect, useRef, useState } from 'react'
import { getDocument, GlobalWorkerOptions, TextLayer } from 'pdfjs-dist'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
import 'pdfjs-dist/web/pdf_viewer.css'

GlobalWorkerOptions.workerSrc = worker

function normalized(value) {
  return value.normalize('NFKC').toLowerCase().replace(/[\s\u00ad]/g, '')
}

export default function PdfPage({ file, page, quote, magnify = false }) {
  const scrollContainer = useRef(null)
  const frame = useRef(null)
  const lens = useRef(null)
  const hasRendered = useRef(false)
  const [zoom, setZoom] = useState(1)

  function moveLens(event) {
    const target = lens.current
    const source = canvas.current
    if (!target || !source?.width || event.pointerType === 'touch' || zoom !== 1) return
    const bounds = source.getBoundingClientRect()
    const x = event.clientX - bounds.left
    const y = event.clientY - bounds.top
    const scale = source.width / bounds.width
    const size = Math.min(source.width, source.height, 80 * scale)
    const left = Math.min(source.width - size, Math.max(0, x * scale - size / 2))
    const top = Math.min(source.height - size, Math.max(0, y * scale - size / 2))
    const context = target.getContext('2d')
    context.drawImage(source, left, top, size, size, 0, 0, 160, 160)
    const magnification = 160 / size
    for (const highlight of textLayer.current.querySelectorAll('.pdf-match')) {
      const rect = highlight.getBoundingClientRect()
      context.fillStyle = getComputedStyle(highlight).backgroundColor
      context.fillRect(
        ((rect.left - bounds.left) * scale - left) * magnification,
        ((rect.top - bounds.top) * scale - top) * magnification,
        rect.width * scale * magnification,
        rect.height * scale * magnification,
      )
    }
    target.style.left = Math.min(Math.max(x - 80, 0), Math.max(bounds.width - 160, 0)) + 'px'
    target.style.top = Math.min(Math.max(y - 80, 0), Math.max(bounds.height - 160, 0)) + 'px'
    target.hidden = false
  }

  function hideLens() {
    if (lens.current) lens.current.hidden = true
  }

  useEffect(() => {
    hideLens()
    setZoom(1)
  }, [page, magnify])

  const canvas = useRef(null)
  const textLayer = useRef(null)
  const [width, setWidth] = useState(280)
  const [pdf, setPdf] = useState(null)
  const [status, setStatus] = useState('loading')

  // 1. Observe the non-zoomed outer scroll wrapper and ignore scrollbar width jitter (<= 20px)
  useEffect(() => {
    const el = scrollContainer.current
    if (!el) return
    const observer = new ResizeObserver(([entry]) => {
      const nextWidth = Math.floor(entry.contentRect.width)
      if (nextWidth > 0) {
        setWidth((prev) => (Math.abs(prev - nextWidth) > 20 ? nextWidth : prev))
      }
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    let active = true
    let task
    hasRendered.current = false
    setStatus('loading')

    file.arrayBuffer().then((data) => {
      if (!active) return
      task = getDocument({ data, useSystemFonts: true })
      return task.promise
    }).then((doc) => {
      if (active && doc) setPdf(doc)
    }).catch(() => {
      if (active) setStatus('failed')
    })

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
      // 2. Only show "Loading page..." if no page has been painted yet
      if (!hasRendered.current) setStatus('loading')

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
      const [content] = await Promise.all([source.getTextContent(), rendering.promise])
      if (!active) return
      layer = new TextLayer({ textContentSource: content, container: overlay, viewport })
      await layer.render()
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
      hasRendered.current = true
      setStatus(start >= 0 ? 'matched' : 'unmatched')
    }

    render().catch(() => {
      if (active) setStatus('failed')
    })

    return () => {
      active = false
      layer?.cancel()
      rendering?.cancel()
    }
  }, [pdf, width, page, quote])

  return (
    <div>
      {magnify && (
        <div className="pdf-zoom-controls">
          <button type="button" onClick={() => setZoom(Math.max(1, zoom - 0.5))} disabled={zoom === 1}>
            Zoom out
          </button>
          <output>{Math.round(zoom * 100)}%</output>
          <button type="button" onClick={() => setZoom(Math.min(3, zoom + 0.5))} disabled={zoom === 3}>
            Zoom in
          </button>
        </div>
      )}
      <div className="pdf-zoom-scroll" ref={scrollContainer} onScroll={hideLens}>
        <div
          className="page-preview"
          style={{ zoom }}
          onPointerMove={magnify ? moveLens : undefined}
          onPointerLeave={hideLens}
          ref={frame}
          aria-label={`PDF page ${page}`}
          hidden={status === 'failed'}
        >
          <canvas ref={canvas} aria-hidden="true" />
          <div className="textLayer" ref={textLayer} />
          {magnify && <canvas className="pdf-lens" ref={lens} width={160} height={160} hidden aria-hidden="true" />}
          {status === 'loading' && <p className="preview-loading">Loading page…</p>}
        </div>
      </div>
      {status === 'unmatched' && (
        <p className="hint mt-2">The exact quote is highlighted above. This PDF’s text layer could not align it on the page.</p>
      )}
      {status === 'failed' && <p className="hint">Page preview unavailable. You can still read the exact quote above.</p>}
    </div>
  )
}
