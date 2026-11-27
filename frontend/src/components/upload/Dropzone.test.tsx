import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { Dropzone } from './Dropzone'

describe('Dropzone', () => {
  it('rejects non-PDF files', () => {
    const onFileSelected = vi.fn()
    render(<Dropzone onFileSelected={onFileSelected} />)
    const input = document.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File(['x'], 'notes.txt', { type: 'text/plain' })
    fireEvent.change(input, { target: { files: [file] } })
    expect(screen.getByText(/Only PDF files are accepted/i)).toBeInTheDocument()
    expect(onFileSelected).not.toHaveBeenCalled()
  })

  it('rejects empty files', () => {
    const onFileSelected = vi.fn()
    render(<Dropzone onFileSelected={onFileSelected} />)
    const input = document.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File([], 'empty.pdf', { type: 'application/pdf' })
    fireEvent.change(input, { target: { files: [file] } })
    expect(screen.getByText(/File is empty/i)).toBeInTheDocument()
    expect(onFileSelected).not.toHaveBeenCalled()
  })

  it('accepts valid PDF and calls callback', () => {
    const onFileSelected = vi.fn()
    render(<Dropzone onFileSelected={onFileSelected} />)
    const input = document.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File(['%PDF-1.4'], 'invoice.pdf', { type: 'application/pdf' })
    fireEvent.change(input, { target: { files: [file] } })
    expect(onFileSelected).toHaveBeenCalledWith(file)
  })
})