import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { InvoiceInfoPanel } from './InvoiceInfoPanel'
import type { InvoiceExtraction } from '../../types/invoice'

const extraction: InvoiceExtraction = {
  invoice_metadata: {
    invoice_number: 'INV-01',
    invoice_date: '2026-01-01',
    due_date: null,
    po_number: null,
    po_date: null,
    invoice_type: null,
    currency: 'INR',
    place_of_supply: null,
    reverse_charge: null,
  },
  seller: { name: 'Seller Co', address: null, gstin: null, pan: null, state: null, state_code: null, email: null, phone: null },
  buyer: { name: 'Buyer Co', billing_address: null, shipping_address: null, gstin: null, pan: null, state: null, state_code: null, email: null, phone: null },
  line_items: [
    {
      sr_no: 1,
      description: 'Widget',
      hsn_sac: '9983',
      quantity: '2',
      unit: 'pcs',
      rate: '100',
      discount: null,
      taxable_value: '200',
      tax_rate: '18',
      cgst_rate: null,
      cgst_amount: '18',
      sgst_rate: null,
      sgst_amount: '18',
      igst_rate: null,
      igst_amount: null,
      cess_rate: null,
      cess_amount: null,
      total_amount: '236',
    },
  ],
  tax_details: { tax_mode: null, cgst_total: '18', sgst_total: '18', igst_total: null, cess_total: null, total_tax: '36' },
  totals: {
    currency: 'INR',
    subtotal: '200',
    total_taxable_value: '200',
    total_tax: '36',
    other_charges: null,
    pre_rounding_total: null,
    round_off: null,
    grand_total: '236',
    amount_in_words: { en: 'Two hundred thirty six' },
  },
  additional_information: { bank_name: null, account_number: null, ifsc: null, upi_id: null, payment_terms: null, notes: null, authorized_signatory: null },
  reverse_charge_normalized: false,
}

describe('InvoiceInfoPanel', () => {
  it('renders invoice number and line item', () => {
    render(<InvoiceInfoPanel extraction={extraction} grounding={null} selectedFieldPath={null} onSelectField={() => {}} />)
    expect(screen.getByText('INV-01')).toBeInTheDocument()
    expect(screen.getByText('Widget')).toBeInTheDocument()
    expect(screen.getByText('Two hundred thirty six')).toBeInTheDocument()
  })

  it('renders empty state when no extraction', () => {
    render(<InvoiceInfoPanel extraction={null} grounding={null} selectedFieldPath={null} onSelectField={() => {}} />)
    expect(screen.getByText(/No extraction results yet/i)).toBeInTheDocument()
  })
})