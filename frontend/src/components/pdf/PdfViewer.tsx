import { useCallback, useEffect, useRef, useState } from 'react'
import { Document, Page, pdfjs } from 'react-pdf'
import 'react-pdf/dist/Page/AnnotationLayer.css'
import 'react-pdf/dist/Page/TextLayer.css'
import { Button } from '../ui/button'
import { toCssPercent } from '../../source-mapping/adapter'
import type { FieldGrounding, GroundingReport } from '../../types/invoice'

pdfjs.GlobalWorkerOptions.workerSrc = new URL('pdfjs-dist/build/pdf.worker.min.mjs', import.meta.url).toString()

interface PdfViewerProps {
  fileUrl: string | null
  currentPage: number
  onPageChange: (page: number) => void
  zoom: number
  onZoomChange: (zoom: number) => void
  grounding: GroundingReport | null
  selectedFieldPath: string | null
  onSelectField: (fieldPath: string) => void
  onDocumentLoad?: (numPages: number) => void
}

interface Candidate {
  fieldPath: string
  value: string | null
  bbox: [number, number, number, number]
}

export function PdfViewer({
  fileUrl,
  currentPage,
  onPageChange,
  zoom,
  onZoomChange,
  grounding,
  selectedFieldPath,
  onSelectField,
  onDocumentLoad,
}: PdfViewerProps) {
  const [numPages, setNumPages] = useState(0)
  const [loadError, setLoadError] = useState<string | null>(null)
  const pageWrapperRef = useRef<HTMLDivElement>(null)
  const selectedOverlayRef = useRef<HTMLDivElement>(null)
  const [candidates, setCandidates] = useState<Candidate[]>([])
  const [menuPos, setMenuPos] = useState<{ x: number; y: number } | null>(null)

  const onLoadSuccess = useCallback(
    ({ numPages: n }: { numPages: number }) => {
      setNumPages(n)
      setLoadError(null)
      onDocumentLoad?.(n)
    },
    [onDocumentLoad],
  )

  useEffect(() => {
    setNumPages(0)
    setLoadError(null)
  }, [fileUrl])

  // Scroll to the selected bounding box when it changes or the page renders.
  useEffect(() => {
    const el = selectedOverlayRef.current
    if (!el) return
    const raf = requestAnimationFrame(() => {
      el.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'center' })
    })
    return () => cancelAnimationFrame(raf)
  }, [selectedFieldPath, currentPage, zoom, numPages])

  if (!fileUrl) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-slate-500">
        No document loaded.
      </div>
    )
  }

  const pageFields: Candidate[] = []
  if (grounding) {
    for (const [path, g] of Object.entries(grounding.fields)) {
      if (g.page === currentPage && g.bbox && g.status !== 'not_found') {
        pageFields.push({ fieldPath: path, value: g.value, bbox: g.bbox as [number, number, number, number] })
      }
    }
  }

  const selectedField = pageFields.find((c) => c.fieldPath === selectedFieldPath) ?? null

  function handlePageClick(e: React.MouseEvent<HTMLDivElement>) {
    const wrapper = pageWrapperRef.current
    if (!wrapper) return
    const rect = wrapper.getBoundingClientRect()
    const x = (e.clientX - rect.left) / rect.width
    const y = (e.clientY - rect.top) / rect.height
    if (x < 0 || x > 1 || y < 0 || y > 1) return

    const hits = pageFields.filter((c) => {
      const [x1, y1, x2, y2] = c.bbox
      return x >= x1 && x <= x2 && y >= y1 && y <= y2
    })

    if (hits.length === 0) {
      setCandidates([])
      setMenuPos(null)
      return
    }
    if (hits.length === 1) {
      setCandidates([])
      setMenuPos(null)
      onSelectField(hits[0].fieldPath)
      return
    }
    // Ambiguous: let the user choose instead of guessing.
    setCandidates(hits)
    setMenuPos({ x: e.clientX - rect.left, y: e.clientY - rect.top })
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between gap-2 border-b border-slate-200 bg-white px-3 py-2">
        <div className="flex items-center gap-2">
          <Button size="sm" variant="outline" onClick={() => onPageChange(Math.max(1, currentPage - 1))} disabled={currentPage <= 1}>
            Prev
          </Button>
          <span className="text-sm text-slate-700">
            Page {numPages ? currentPage : '-'} / {numPages || '-'}
          </span>
          <Button
            size="sm"
            variant="outline"
            onClick={() => onPageChange(Math.min(numPages || currentPage, currentPage + 1))}
            disabled={numPages === 0 || currentPage >= numPages}
          >
            Next
          </Button>
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" variant="outline" onClick={() => onZoomChange(Math.max(0.5, +(zoom - 0.25).toFixed(2)))}>
            -
          </Button>
          <span className="text-sm text-slate-700">{Math.round(zoom * 100)}%</span>
          <Button size="sm" variant="outline" onClick={() => onZoomChange(Math.min(3, +(zoom + 0.25).toFixed(2)))}>
            +
          </Button>
        </div>
      </div>
      <div className="flex-1 overflow-auto bg-slate-100 p-4">
        <div className="mx-auto w-fit">
          <Document file={fileUrl} onLoadSuccess={onLoadSuccess} onLoadError={(e) => setLoadError(e.message)}>
            {loadError ? (
              <div className="text-sm text-red-600">{loadError}</div>
            ) : (
              <div
                ref={pageWrapperRef}
                className="relative inline-block shadow cursor-crosshair"
                onClick={handlePageClick}
              >
                <Page pageNumber={currentPage || 1} scale={zoom} />
                {pageFields.map((c) => {
                  const percent = toCssPercent(c.bbox)
                  if (!percent) return null
                  const isSelected = c.fieldPath === selectedFieldPath
                  return (
                    <div
                      key={c.fieldPath}
                      ref={isSelected ? selectedOverlayRef : undefined}
                      data-field={c.fieldPath}
                      className={`pointer-events-none absolute border-2 ${
                        isSelected ? 'border-amber-500 bg-amber-300/40' : 'border-sky-500/70 bg-sky-300/20'
                      }`}
                      style={percent}
                      title={`${c.fieldPath}${c.value ? `: ${c.value}` : ''}`}
                    />
                  )
                })}
                {candidates.length > 0 && menuPos && (
                  <div
                    className="absolute z-20 w-56 rounded-md border border-slate-200 bg-white p-2 shadow-lg"
                    style={{ left: `${menuPos.x}px`, top: `${menuPos.y}px` }}
                  >
                    <p className="mb-1 text-xs font-medium text-slate-600">Multiple fields overlap. Choose one:</p>
                    <ul className="space-y-1">
                      {candidates.map((c) => (
                        <li key={c.fieldPath}>
                          <button
                            type="button"
                            className="w-full rounded px-2 py-1 text-left text-xs hover:bg-slate-100"
                            onClick={(ev) => {
                              ev.stopPropagation()
                              setCandidates([])
                              setMenuPos(null)
                              onSelectField(c.fieldPath)
                            }}
                          >
                            <span className="font-medium">{c.fieldPath}</span>
                            {c.value ? <span className="ml-1 text-slate-500">({c.value})</span> : null}
                          </button>
                        </li>
                      ))}
                    </ul>
                    <button
                      type="button"
                      className="mt-1 w-full rounded px-2 py-1 text-left text-xs text-slate-500 hover:bg-slate-100"
                      onClick={(ev) => {
                        ev.stopPropagation()
                        setCandidates([])
                        setMenuPos(null)
                      }}
                    >
                      Cancel
                  </button>
                  </div>
                )}
              </div>
            )}
          </Document>
        </div>
      </div>
    </div>
  )
}