import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { Field } from './Field'

describe('Field', () => {
  it('renders missing value as dash', () => {
    render(<Field label="Invoice number" value={null} />)
    expect(screen.getByText('—')).toBeInTheDocument()
  })

  it('renders multilingual text', () => {
    render(<Field label="Name" value="क्रेता नाम" />)
    expect(screen.getByText('क्रेता नाम')).toBeInTheDocument()
  })

  it('calls onSelect when clicked', () => {
    const onSelect = vi.fn()
    render(<Field label="GSTIN" value="27ABCDE" fieldPath="seller.gstin" onSelect={onSelect} />)
    fireEvent.click(screen.getByRole('button'))
    expect(onSelect).toHaveBeenCalledWith('seller.gstin')
  })

  it('renders grounding status badge', () => {
    render(
      <Field
        label="GSTIN"
        value="27ABCDE"
        grounding={{ value: '27ABCDE', page: 1, bbox: [0, 0, 1, 1], status: 'matched', method: null, matched_text: null, candidates: 1 }}
      />,
    )
    expect(screen.getByText('matched')).toBeInTheDocument()
  })
})