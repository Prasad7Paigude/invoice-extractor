import { useState } from 'react'
import { PdfViewer } from './components/pdf/PdfViewer'
import { Dropzone } from './components/upload/Dropzone'
import { InvoiceInfoPanel } from './components/extraction/InvoiceInfoPanel'
import { Button } from './components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from './components/ui/card'
import { Badge } from './components/ui/badge'
import { uploadInvoice, extractInvoice, getFileUrl } from './services/invoiceService'
import { getApiErrorMessage } from './services/api'
import type { UploadResponse, ExtractionResponse } from './types/invoice'
import { groundingToFieldSource } from './source-mapping/types'

type Status = 'idle' | 'uploading' | 'processing' | 'extracting' | 'completed' | 'error'

export default function App() {
  const [status, setStatus] = useState<Status>('idle')
  const [document, setDocument] = useState<UploadResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [currentPage, setCurrentPage] = useState(1)
  const [zoom, setZoom] = useState(1)
  const [selectedFieldPath, setSelectedFieldPath] = useState<string | null>(null)
  const [grounding, setGrounding] = useState<UploadResponse['grounding']>(null)
  const [extraction, setExtraction] = useState<UploadResponse['semantic_extraction']>(null)

  const fileUrl = document ? getFileUrl(document.document_id) : null

  async function handleUpload(file: File) {
    setStatus('uploading')
    setError(null)
    setDocument(null)
    setExtraction(null)
    setGrounding(null)
    setSelectedFieldPath(null)
    try {
      const result = await uploadInvoice(file)
      setDocument(result)
      setExtraction(result.semantic_extraction)
      setGrounding(result.grounding)
      setCurrentPage(1)
      setStatus('completed')
    } catch (e) {
      setError(getApiErrorMessage(e))
      setStatus('error')
    }
  }

  async function handleExtract() {
    if (!document) return
    setStatus('extracting')
    setError(null)
    try {
      const result: ExtractionResponse = await extractInvoice(document.document_id)
      setExtraction(result.extraction)
      setGrounding(result.grounding)
      // Refresh stored results to keep document in sync.
      setDocument((prev) =>
        prev
          ? {
              ...prev,
              semantic_extraction: result.extraction,
              grounding: result.grounding,
              extraction_status: 'completed',
            }
          : prev,
      )
      setStatus('completed')
    } catch (e) {
      setError(getApiErrorMessage(e))
      setStatus('error')
    }
  }

  function handleSelectField(path: string) {
    setSelectedFieldPath(path)
    const source = groundingToFieldSource(grounding, path, null)
    const loc = source?.locations[0]
    if (loc?.page) {
      setCurrentPage(loc.page)
    }
  }

  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3">
        <div className="flex items-center gap-3">
          <h1 className="text-lg font-semibold text-slate-900">Invoice Intelligence</h1>
          <Badge className="bg-slate-100 text-slate-600">MVP</Badge>
        </div>
        <div className="flex items-center gap-2 text-sm text-slate-600">
          {document && <span className="truncate max-w-[240px]">{document.filename}</span>}
          {document && (
            <Badge className="bg-slate-100 text-slate-600">
              {document.page_count} page{document.page_count === 1 ? '' : 's'}
            </Badge>
          )}
          <Badge
            className={
              status === 'completed'
                ? 'bg-emerald-100 text-emerald-700'
                : status === 'error'
                  ? 'bg-red-100 text-red-700'
                  : 'bg-slate-100 text-slate-600'
            }
          >
            {status}
          </Badge>
        </div>
      </header>

      <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-900">
        Uploaded invoices are processed temporarily and are not stored permanently. They may
        contain sensitive business information. The free backend can sleep when idle, so the
        first request after a pause may take longer than usual.
      </div>

      <main className="grid flex-1 grid-cols-1 gap-0 overflow-hidden lg:grid-cols-2">
        <div className="flex flex-col border-r border-slate-200">
          <div className="border-b border-slate-200 bg-white p-3">
            <Dropzone onFileSelected={handleUpload} disabled={status === 'uploading' || status === 'extracting'} />
            <div className="mt-2 flex items-center gap-2">
              <Button onClick={handleExtract} disabled={!document || status === 'extracting' || status === 'uploading'} size="sm">
                {status === 'extracting' ? 'Extracting…' : 'Extract invoice'}
              </Button>
              {document?.extraction_status === 'failed' && document.extraction_error && (
                <span className="text-xs text-red-600">{document.extraction_error}</span>
              )}
            </div>
          </div>
          <div className="flex-1 overflow-hidden">
            <PdfViewer
              fileUrl={fileUrl}
              currentPage={currentPage}
              onPageChange={setCurrentPage}
              zoom={zoom}
              onZoomChange={setZoom}
              grounding={grounding}
              selectedFieldPath={selectedFieldPath}
              onSelectField={handleSelectField}
              onDocumentLoad={(n) => {
                if (!document) return
                if (currentPage > n) setCurrentPage(1)
              }}
            />
          </div>
        </div>

        <div className="flex flex-col overflow-hidden">
          <Card className="m-3 flex-1 overflow-hidden">
            <CardHeader className="border-b border-slate-200">
              <CardTitle>Extracted invoice information</CardTitle>
            </CardHeader>
            <CardContent className="h-[calc(100%-3.5rem)] overflow-hidden p-0">
              {status === 'uploading' && <StateMessage message="Uploading and processing PDF…" />}
              {status === 'extracting' && <StateMessage message="Running Gemini extraction and source grounding…" />}
              {status === 'error' && <StateMessage message={error ?? 'An error occurred.'} tone="error" />}
              {status === 'completed' && (
                <InvoiceInfoPanel
                  extraction={extraction}
                  grounding={grounding}
                  selectedFieldPath={selectedFieldPath}
                  onSelectField={handleSelectField}
                />
              )}
              {status === 'idle' && <StateMessage message="Upload a PDF invoice to begin." />}
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  )
}

function StateMessage({ message, tone = 'info' }: { message: string; tone?: 'info' | 'error' }) {
  return (
    <div className={`flex h-full items-center justify-center p-6 text-sm ${tone === 'error' ? 'text-red-600' : 'text-slate-500'}`}>
      {message}
    </div>
  )
}