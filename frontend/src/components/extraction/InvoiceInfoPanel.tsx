import { useEffect, useRef } from 'react'
import { Field } from './Field'
import type { InvoiceExtraction, FieldGrounding, GroundingReport } from '../../types/invoice'
import { formatMoney } from '../../lib/format'

interface Props {
  extraction: InvoiceExtraction | null
  grounding: GroundingReport | null
  selectedFieldPath: string | null
  onSelectField: (path: string) => void
}

function g(grounding: GroundingReport | null, path: string): FieldGrounding | null {
  return grounding?.fields[path] ?? null
}

export function InvoiceInfoPanel({ extraction, grounding, selectedFieldPath, onSelectField }: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!selectedFieldPath || !containerRef.current) return
    const el = containerRef.current.querySelector(`[data-field-path="${selectedFieldPath}"]`)
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }, [selectedFieldPath])

  if (!extraction) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-slate-500">
        No extraction results yet. Upload a PDF and run extraction.
      </div>
    )
  }

  const m = extraction.invoice_metadata
  const seller = extraction.seller
  const buyer = extraction.buyer
  const tax = extraction.tax_details
  const totals = extraction.totals
  const additional = extraction.additional_information

  return (
    <div ref={containerRef} className="h-full overflow-auto p-4 space-y-4">
      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-900">Invoice metadata</h2>
        <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
          <Field label="Invoice number" value={m.invoice_number} fieldPath="invoice_metadata.invoice_number" grounding={g(grounding, 'invoice_metadata.invoice_number')} selected={selectedFieldPath === 'invoice_metadata.invoice_number'} onSelect={onSelectField} />
          <Field label="Invoice date" value={m.invoice_date} fieldPath="invoice_metadata.invoice_date" grounding={g(grounding, 'invoice_metadata.invoice_date')} selected={selectedFieldPath === 'invoice_metadata.invoice_date'} onSelect={onSelectField} />
          <Field label="Due date" value={m.due_date} fieldPath="invoice_metadata.due_date" grounding={g(grounding, 'invoice_metadata.due_date')} selected={selectedFieldPath === 'invoice_metadata.due_date'} onSelect={onSelectField} />
          <Field label="PO number" value={m.po_number} fieldPath="invoice_metadata.po_number" grounding={g(grounding, 'invoice_metadata.po_number')} selected={selectedFieldPath === 'invoice_metadata.po_number'} onSelect={onSelectField} />
          <Field label="PO date" value={m.po_date} fieldPath="invoice_metadata.po_date" grounding={g(grounding, 'invoice_metadata.po_date')} selected={selectedFieldPath === 'invoice_metadata.po_date'} onSelect={onSelectField} />
          <Field label="Invoice type" value={m.invoice_type} fieldPath="invoice_metadata.invoice_type" grounding={g(grounding, 'invoice_metadata.invoice_type')} selected={selectedFieldPath === 'invoice_metadata.invoice_type'} onSelect={onSelectField} />
          <Field label="Currency" value={m.currency} fieldPath="invoice_metadata.currency" grounding={g(grounding, 'invoice_metadata.currency')} selected={selectedFieldPath === 'invoice_metadata.currency'} onSelect={onSelectField} />
          <Field label="Place of supply" value={m.place_of_supply} fieldPath="invoice_metadata.place_of_supply" grounding={g(grounding, 'invoice_metadata.place_of_supply')} selected={selectedFieldPath === 'invoice_metadata.place_of_supply'} onSelect={onSelectField} />
          <Field label="Reverse charge" value={m.reverse_charge} fieldPath="invoice_metadata.reverse_charge" grounding={g(grounding, 'invoice_metadata.reverse_charge')} selected={selectedFieldPath === 'invoice_metadata.reverse_charge'} onSelect={onSelectField} />
          <Field label="Reverse charge (normalized)" value={extraction.reverse_charge_normalized} />
        </div>
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-900">Seller</h2>
        <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
          <Field label="Name" value={seller.name} fieldPath="seller.name" grounding={g(grounding, 'seller.name')} selected={selectedFieldPath === 'seller.name'} onSelect={onSelectField} />
          <Field label="GSTIN" value={seller.gstin} fieldPath="seller.gstin" grounding={g(grounding, 'seller.gstin')} selected={selectedFieldPath === 'seller.gstin'} onSelect={onSelectField} />
          <Field label="PAN" value={seller.pan} fieldPath="seller.pan" grounding={g(grounding, 'seller.pan')} selected={selectedFieldPath === 'seller.pan'} onSelect={onSelectField} />
          <Field label="State" value={seller.state} fieldPath="seller.state" grounding={g(grounding, 'seller.state')} selected={selectedFieldPath === 'seller.state'} onSelect={onSelectField} />
          <Field label="State code" value={seller.state_code} fieldPath="seller.state_code" grounding={g(grounding, 'seller.state_code')} selected={selectedFieldPath === 'seller.state_code'} onSelect={onSelectField} />
          <Field label="Email" value={seller.email} fieldPath="seller.email" grounding={g(grounding, 'seller.email')} selected={selectedFieldPath === 'seller.email'} onSelect={onSelectField} />
          <Field label="Phone" value={seller.phone} fieldPath="seller.phone" grounding={g(grounding, 'seller.phone')} selected={selectedFieldPath === 'seller.phone'} onSelect={onSelectField} />
          <Field label="Address" value={seller.address} fieldPath="seller.address" grounding={g(grounding, 'seller.address')} selected={selectedFieldPath === 'seller.address'} onSelect={onSelectField} className="sm:col-span-2" />
        </div>
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-900">Buyer</h2>
        <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
          <Field label="Name" value={buyer.name} fieldPath="buyer.name" grounding={g(grounding, 'buyer.name')} selected={selectedFieldPath === 'buyer.name'} onSelect={onSelectField} />
          <Field label="GSTIN" value={buyer.gstin} fieldPath="buyer.gstin" grounding={g(grounding, 'buyer.gstin')} selected={selectedFieldPath === 'buyer.gstin'} onSelect={onSelectField} />
          <Field label="PAN" value={buyer.pan} fieldPath="buyer.pan" grounding={g(grounding, 'buyer.pan')} selected={selectedFieldPath === 'buyer.pan'} onSelect={onSelectField} />
          <Field label="State" value={buyer.state} fieldPath="buyer.state" grounding={g(grounding, 'buyer.state')} selected={selectedFieldPath === 'buyer.state'} onSelect={onSelectField} />
          <Field label="State code" value={buyer.state_code} fieldPath="buyer.state_code" grounding={g(grounding, 'buyer.state_code')} selected={selectedFieldPath === 'buyer.state_code'} onSelect={onSelectField} />
          <Field label="Email" value={buyer.email} fieldPath="buyer.email" grounding={g(grounding, 'buyer.email')} selected={selectedFieldPath === 'buyer.email'} onSelect={onSelectField} />
          <Field label="Phone" value={buyer.phone} fieldPath="buyer.phone" grounding={g(grounding, 'buyer.phone')} selected={selectedFieldPath === 'buyer.phone'} onSelect={onSelectField} />
          <Field label="Billing address" value={buyer.billing_address} fieldPath="buyer.billing_address" grounding={g(grounding, 'buyer.billing_address')} selected={selectedFieldPath === 'buyer.billing_address'} onSelect={onSelectField} className="sm:col-span-2" />
          <Field label="Shipping address" value={buyer.shipping_address} fieldPath="buyer.shipping_address" grounding={g(grounding, 'buyer.shipping_address')} selected={selectedFieldPath === 'buyer.shipping_address'} onSelect={onSelectField} className="sm:col-span-2" />
        </div>
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-900">Tax details</h2>
        <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
          <Field label="Tax mode" value={tax.tax_mode} fieldPath="tax_details.tax_mode" grounding={g(grounding, 'tax_details.tax_mode')} selected={selectedFieldPath === 'tax_details.tax_mode'} onSelect={onSelectField} />
          <Field label="CGST total" value={formatMoney(tax.cgst_total)} fieldPath="tax_details.cgst_total" grounding={g(grounding, 'tax_details.cgst_total')} selected={selectedFieldPath === 'tax_details.cgst_total'} onSelect={onSelectField} />
          <Field label="SGST total" value={formatMoney(tax.sgst_total)} fieldPath="tax_details.sgst_total" grounding={g(grounding, 'tax_details.sgst_total')} selected={selectedFieldPath === 'tax_details.sgst_total'} onSelect={onSelectField} />
          <Field label="IGST total" value={formatMoney(tax.igst_total)} fieldPath="tax_details.igst_total" grounding={g(grounding, 'tax_details.igst_total')} selected={selectedFieldPath === 'tax_details.igst_total'} onSelect={onSelectField} />
          <Field label="Cess total" value={formatMoney(tax.cess_total)} fieldPath="tax_details.cess_total" grounding={g(grounding, 'tax_details.cess_total')} selected={selectedFieldPath === 'tax_details.cess_total'} onSelect={onSelectField} />
          <Field label="Total tax" value={formatMoney(tax.total_tax)} fieldPath="tax_details.total_tax" grounding={g(grounding, 'tax_details.total_tax')} selected={selectedFieldPath === 'tax_details.total_tax'} onSelect={onSelectField} />
        </div>
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-900">Line items</h2>
        <div className="overflow-x-auto">
          <table className="min-w-full text-xs">
            <thead className="bg-slate-100 text-slate-600">
              <tr>
                <th className="px-2 py-1 text-left">#</th>
                <th className="px-2 py-1 text-left">Description</th>
                <th className="px-2 py-1 text-left">HSN/SAC</th>
                <th className="px-2 py-1 text-right">Qty</th>
                <th className="px-2 py-1 text-left">Unit</th>
                <th className="px-2 py-1 text-right">Rate</th>
                <th className="px-2 py-1 text-right">Discount</th>
                <th className="px-2 py-1 text-right">Taxable</th>
                <th className="px-2 py-1 text-right">GST %</th>
                <th className="px-2 py-1 text-right">CGST</th>
                <th className="px-2 py-1 text-right">SGST</th>
                <th className="px-2 py-1 text-right">IGST</th>
                <th className="px-2 py-1 text-right">Cess</th>
                <th className="px-2 py-1 text-right">Total</th>
              </tr>
            </thead>
            <tbody>
              {extraction.line_items.map((item, idx) => {
                const rowKey = item.sr_no != null ? String(item.sr_no) : String(idx + 1)
                const path = (field: string) => `line_items.${rowKey}.${field}`
                const cell = (field: keyof typeof item, _label: string, money = false) => {
                  const p = path(field)
                  const groundingField = g(grounding, p)
                  const raw = item[field]
                  const display = money ? formatMoney(raw as string | null) : (raw ?? '—')
                  return (
                    <td
                      key={field}
                      data-field-path={p}
                      className={`px-2 py-1 align-top ${groundingField?.status === 'matched' ? 'cursor-pointer hover:bg-slate-50' : ''} ${selectedFieldPath === p ? 'bg-slate-100' : ''}`}
                      onClick={() => onSelectField(p)}
                      title={groundingField?.status}
                    >
                      {display === null ? '—' : String(display)}
                    </td>
                  )
                }
                return (
                  <tr key={idx} className="border-t border-slate-200">
                    <td className="px-2 py-1 align-top">{item.sr_no ?? idx + 1}</td>
                    <td
                      data-field-path={`line_items.${rowKey}.description`}
                      className="px-2 py-1 align-top max-w-[180px] break-words cursor-pointer hover:bg-slate-50"
                      onClick={() => onSelectField(`line_items.${rowKey}.description`)}
                    >
                      {item.description ?? '—'}
                    </td>
                    <td className="px-2 py-1 align-top">{item.hsn_sac ?? '—'}</td>
                    {cell('quantity', 'Qty')}
                    <td className="px-2 py-1 align-top">{item.unit ?? '—'}</td>
                    {cell('rate', 'Rate', true)}
                    {cell('discount', 'Discount', true)}
                    {cell('taxable_value', 'Taxable', true)}
                    <td className="px-2 py-1 align-top text-right">{item.tax_rate ?? '—'}</td>
                    {cell('cgst_amount', 'CGST', true)}
                    {cell('sgst_amount', 'SGST', true)}
                    {cell('igst_amount', 'IGST', true)}
                    {cell('cess_amount', 'Cess', true)}
                    {cell('total_amount', 'Total', true)}
                  </tr>
                )
              })}
              {extraction.line_items.length === 0 && (
                <tr>
                  <td colSpan={14} className="px-2 py-4 text-center text-slate-500">
                    No line items extracted.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <p className="mt-1 text-[10px] text-slate-500">
          Click a cell to navigate to its source location when available.
        </p>
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-900">Financial summary</h2>
        <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
          <Field label="Subtotal" value={formatMoney(totals.subtotal)} fieldPath="totals.subtotal" grounding={g(grounding, 'totals.subtotal')} selected={selectedFieldPath === 'totals.subtotal'} onSelect={onSelectField} />
          <Field label="Total taxable value" value={formatMoney(totals.total_taxable_value)} fieldPath="totals.total_taxable_value" grounding={g(grounding, 'totals.total_taxable_value')} selected={selectedFieldPath === 'totals.total_taxable_value'} onSelect={onSelectField} />
          <Field label="Total tax" value={formatMoney(totals.total_tax)} fieldPath="totals.total_tax" grounding={g(grounding, 'totals.total_tax')} selected={selectedFieldPath === 'totals.total_tax'} onSelect={onSelectField} />
          <Field label="Other charges" value={formatMoney(totals.other_charges)} fieldPath="totals.other_charges" grounding={g(grounding, 'totals.other_charges')} selected={selectedFieldPath === 'totals.other_charges'} onSelect={onSelectField} />
          <Field label="Round-off" value={formatMoney(totals.round_off)} fieldPath="totals.round_off" grounding={g(grounding, 'totals.round_off')} selected={selectedFieldPath === 'totals.round_off'} onSelect={onSelectField} />
          <Field label="Grand total" value={formatMoney(totals.grand_total)} fieldPath="totals.grand_total" grounding={g(grounding, 'totals.grand_total')} selected={selectedFieldPath === 'totals.grand_total'} onSelect={onSelectField} />
          <Field label="Pre-rounding total" value={formatMoney(totals.pre_rounding_total)} fieldPath="totals.pre_rounding_total" grounding={g(grounding, 'totals.pre_rounding_total')} selected={selectedFieldPath === 'totals.pre_rounding_total'} onSelect={onSelectField} />
          <Field label="Currency" value={totals.currency} fieldPath="totals.currency" grounding={g(grounding, 'totals.currency')} selected={selectedFieldPath === 'totals.currency'} onSelect={onSelectField} />
        </div>
        {totals.amount_in_words && (
          <div className="mt-2 space-y-1">
            <span className="text-xs font-medium uppercase tracking-wide text-slate-500">Amount in words</span>
            {Object.entries(totals.amount_in_words).map(([lang, text]) => (
              <p key={lang} className="text-sm text-slate-900">
                <span className="font-medium">{lang}:</span> {text}
              </p>
            ))}
          </div>
        )}
      </section>

      <section>
        <h2 className="mb-2 text-sm font-semibold text-slate-900">Additional information</h2>
        <div className="grid grid-cols-1 gap-1 sm:grid-cols-2">
          <Field label="Bank name" value={additional.bank_name} fieldPath="additional_information.bank_name" grounding={g(grounding, 'additional_information.bank_name')} selected={selectedFieldPath === 'additional_information.bank_name'} onSelect={onSelectField} />
          <Field label="Account number" value={additional.account_number} fieldPath="additional_information.account_number" grounding={g(grounding, 'additional_information.account_number')} selected={selectedFieldPath === 'additional_information.account_number'} onSelect={onSelectField} />
          <Field label="IFSC" value={additional.ifsc} fieldPath="additional_information.ifsc" grounding={g(grounding, 'additional_information.ifsc')} selected={selectedFieldPath === 'additional_information.ifsc'} onSelect={onSelectField} />
          <Field label="UPI ID" value={additional.upi_id} fieldPath="additional_information.upi_id" grounding={g(grounding, 'additional_information.upi_id')} selected={selectedFieldPath === 'additional_information.upi_id'} onSelect={onSelectField} />
          <Field label="Payment terms" value={additional.payment_terms} fieldPath="additional_information.payment_terms" grounding={g(grounding, 'additional_information.payment_terms')} selected={selectedFieldPath === 'additional_information.payment_terms'} onSelect={onSelectField} />
          <Field label="Authorized signatory" value={additional.authorized_signatory} fieldPath="additional_information.authorized_signatory" grounding={g(grounding, 'additional_information.authorized_signatory')} selected={selectedFieldPath === 'additional_information.authorized_signatory'} onSelect={onSelectField} />
          <Field label="Notes" value={additional.notes} fieldPath="additional_information.notes" grounding={g(grounding, 'additional_information.notes')} selected={selectedFieldPath === 'additional_information.notes'} onSelect={onSelectField} className="sm:col-span-2" />
        </div>
      </section>
    </div>
  )
}