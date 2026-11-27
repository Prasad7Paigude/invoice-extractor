# Test Scenarios Matrix (v1.1)

> **Disclaimer:** All companies, GSTINs, PANs, addresses, bank accounts, IFSC codes, UPI IDs, emails, and phone numbers in this dataset are **100% fictional and synthetic**, intended exclusively for software testing.

| Test Capability | Primary Invoices | What to Verify |
|---|---|---|
| **1. Native PDF text extraction** | INV-01, INV-02, INV-03, INV-04, INV-08, INV-09 | Clean Unicode text extraction without OCR fallback. |
| **2. OCR (Devanagari & English)** | INV-05, INV-06, INV-07 (Pages 3, 5) | Zero selectable text; 300 DPI scanned pages with moderate skew/noise. |
| **3. Multilingual text extraction** | INV-02 (Hindi), INV-03 (Marathi), INV-04 (Gujarati), INV-07 (EN+HI+GU) | Genuine Unicode Devanagari & Gujarati characters without missing-glyph boxes. |
| **4. Multipage document processing** | INV-02 (3p), INV-07 (5p), INV-08 (5p) | Header/footer continuity and accurate 1-based page attribution. |
| **5. GST field extraction** | INV-01 to INV-09 | Seller/buyer GSTIN, PAN, state codes, place of supply, HSN/SAC, IGST vs. CGST+SGST. |
| **6. Seller / buyer identification** | INV-01, INV-02, INV-08, INV-09 | Long company names, billing vs. shipping addresses, repeated entity names. |
| **7. Line-item extraction** | INV-01..09 (53 total line items) | Row-scoped `sr_no`-indexed extraction, multiline descriptions, discounts, units. |
| **8. Tax, total & rounding extraction** | INV-04 (IGST), INV-08 (4 slabs), INV-09 (non-zero `+0.28` round-off) | Exact reconciliation of taxable value, GST, `pre_rounding_total`, `round_off`, `grand_total`. |
| **9. Table extraction** | INV-02, INV-07, INV-08, INV-09 | Multi-page tables and A4 landscape table (`INV-08` Page 3). |
| **10. Source-text matching** | INV-01, INV-08, INV-09 | Indian comma formatting, multiple date formats, multilingual strings. |
| **11. Bounding-box accuracy** | INV-01..04, INV-07 (P1,2,4), INV-08, INV-09 | 600 normalized `[x0, y0, x1, y1]` boxes; zero `seller_pan`/`invoice_date` collisions. |
| **12. Hybrid document processing** | INV-07 | Digital P1, P2, P4 vs. 300 DPI scanned P3 (Hindi) & P5 (Gujarati) with corrected footers. |
| **13. Difficult document layouts** | INV-08 | Landscape P3, 90° rotated P4, boundary footer P5, semantic collisions (`27`, `18.00`). |
| **14. Extraction failure / edge handling** | INV-03, INV-04, INV-08 | Graceful `null` handling (`due_date`, `buyer.pan`, `upi_id`, `po_date`). |
