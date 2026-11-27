// TypeScript contracts mirroring the backend Pydantic schemas.
// Keep these in sync with backend/app/schemas/*.py.

export interface WordBox {
  text: string
  bbox: [number, number, number, number]
  page_number: number
  word_index: number
  source: 'native' | 'ocr'
  confidence: number | null
  block_number: number | null
  line_number: number | null
  word_number: number | null
}

export interface PageProcessingResult {
  page_number: number
  width: number
  height: number
  rotation: number
  text: string
  extraction_method: 'native' | 'ocr' | 'none' | 'mixed'
  extraction_status: 'success' | 'no_native_text' | 'failed' | 'empty' | 'ocr_failed'
  words: WordBox[]
  word_count: number
  ocr_language: string | null
  ocr_dpi: number | null
  ocr_confidence_avg: number | null
}

export interface InvoiceMetadata {
  invoice_number: string | null
  invoice_date: string | null
  due_date: string | null
  po_number: string | null
  po_date: string | null
  invoice_type: string | null
  currency: string | null
  place_of_supply: string | null
  reverse_charge: string | null
}

export interface Seller {
  name: string | null
  address: string | null
  gstin: string | null
  pan: string | null
  state: string | null
  state_code: string | null
  email: string | null
  phone: string | null
}

export interface Buyer {
  name: string | null
  billing_address: string | null
  shipping_address: string | null
  gstin: string | null
  pan: string | null
  state: string | null
  state_code: string | null
  email: string | null
  phone: string | null
}

export interface LineItem {
  sr_no: number | null
  description: string | null
  hsn_sac: string | null
  quantity: string | null
  unit: string | null
  rate: string | null
  discount: string | null
  taxable_value: string | null
  tax_rate: string | null
  cgst_rate: string | null
  cgst_amount: string | null
  sgst_rate: string | null
  sgst_amount: string | null
  igst_rate: string | null
  igst_amount: string | null
  cess_rate: string | null
  cess_amount: string | null
  total_amount: string | null
}

export interface TaxDetails {
  tax_mode: string | null
  cgst_total: string | null
  sgst_total: string | null
  igst_total: string | null
  cess_total: string | null
  total_tax: string | null
}

export interface InvoiceTotals {
  currency: string | null
  subtotal: string | null
  total_taxable_value: string | null
  total_tax: string | null
  other_charges: string | null
  pre_rounding_total: string | null
  round_off: string | null
  grand_total: string | null
  amount_in_words: Record<string, string> | null
}

export interface AdditionalInformation {
  bank_name: string | null
  account_number: string | null
  ifsc: string | null
  upi_id: string | null
  payment_terms: string | null
  notes: string | null
  authorized_signatory: string | null
}

export interface InvoiceExtractionCore {
  invoice_metadata: InvoiceMetadata
  seller: Seller
  buyer: Buyer
  line_items: LineItem[]
  tax_details: TaxDetails
  totals: InvoiceTotals
  additional_information: AdditionalInformation
}

export interface InvoiceExtraction extends InvoiceExtractionCore {
  reverse_charge_normalized: boolean | null
}

export interface UploadResponse {
  document_id: string
  filename: string
  page_count: number
  status: 'processed'
  pages: PageProcessingResult[]
  warnings: string[]
  extraction_status: 'not_requested' | 'completed' | 'failed'
  semantic_extraction: InvoiceExtraction | null
  grounding: GroundingReport | null
  extraction_error: string | null
}

export interface ExtractionResponse {
  document_id: string
  status: 'completed'
  model: string
  extraction: InvoiceExtraction
  grounding: GroundingReport | null
}

export interface HealthResponse {
  status: 'ok'
  app: string
  version: string
}

export interface ApiErrorResponse {
  detail: string
  error_code: string
}

// Grounding
export type GroundingStatus = 'matched' | 'unmatched' | 'ambiguous' | 'not_found'

export interface FieldGrounding {
  value: string | null
  page: number | null
  bbox: [number, number, number, number] | null
  status: GroundingStatus
  method: string | null
  matched_text: string | null
  candidates: number
}

export interface GroundingSummary {
  matched: number
  unmatched: number
  ambiguous: number
  not_found: number
  total: number
}

export interface GroundingReport {
  fields: Record<string, FieldGrounding>
  summary: GroundingSummary
  algorithm_version: string
}