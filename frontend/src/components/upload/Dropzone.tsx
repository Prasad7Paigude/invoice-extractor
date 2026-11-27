import { useRef, useState } from 'react'
import { Button } from '../ui/button'

const MAX_UPLOAD_BYTES = Number(import.meta.env.VITE_MAX_UPLOAD_MB ?? 20) * 1024 * 1024

interface DropzoneProps {
  onFileSelected: (file: File) => void
  disabled?: boolean
  error?: string | null
}

export function Dropzone({ onFileSelected, disabled, error }: DropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)

  function validate(file: File): string | null {
    if (!file.name.toLowerCase().endsWith('.pdf') && file.type !== 'application/pdf') {
      return 'Only PDF files are accepted.'
    }
    if (file.size > MAX_UPLOAD_BYTES) {
      return `File is too large. Maximum size is ${Math.round(MAX_UPLOAD_BYTES / (1024 * 1024))} MB.`
    }
    if (file.size === 0) {
      return 'File is empty.'
    }
    return null
  }

  function handleFile(file: File | null) {
    if (!file) return
    const err = validate(file)
    if (err) {
      setLocalError(err)
      return
    }
    setLocalError(null)
    onFileSelected(file)
  }

  return (
    <div className="space-y-2">
      <div
        className={`flex flex-col items-center justify-center rounded-lg border-2 border-dashed p-6 text-center transition-colors ${
          dragging ? 'border-slate-500 bg-slate-50' : 'border-slate-300 bg-white'
        } ${disabled ? 'opacity-60' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          if (!disabled) setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          if (disabled) return
          handleFile(e.dataTransfer.files?.[0] ?? null)
        }}
      >
        <p className="text-sm text-slate-600">Drag and drop a PDF invoice here</p>
        <p className="mt-1 text-xs text-slate-500">or</p>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="mt-2"
          disabled={disabled}
          onClick={() => inputRef.current?.click()}
        >
          Select PDF
        </Button>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          className="hidden"
          onChange={(e) => handleFile(e.target.files?.[0] ?? null)}
        />
      </div>
      {(localError || error) && (
        <p className="text-sm text-red-600">{localError || error}</p>
      )}
    </div>
  )
}