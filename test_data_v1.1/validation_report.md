# Independent Validation Report — Dataset v1.1

**Date:** 2026-11-27  
**Dataset:** `test_data_v1.1/` (9 PDFs, 25 pages total, 9 ground-truth JSONs)

## 1. Summary of Checks
| Validation Category | Status | Evidence & Counts |
|---|---|---|
| **Original `test_data/` Preservation** | **PASS** *(PROGRAMMATICALLY VERIFIED)* | All 22 original files in `test_data/` have identical SHA-256 hashes before and after v1.1 creation. |
| **File Hash Comparison (`file_hash_comparison.json`)** | **PASS** *(PROGRAMMATICALLY VERIFIED)* | `7` PDFs identical (`INV-01`–`INV-06`, `INV-08`), `1` PDF modified (`INV-07`), `1` PDF added (`INV-09`). |
| **PDF Integrity & Page Counts** | **PASS** *(PROGRAMMATICALLY VERIFIED)* | All 9 PDFs open cleanly via `pypdf` and `pdfplumber`; total = `25` pages (`9/9` match manifest & JSON). |
| **JSON Schema Validation** | **PASS** *(PROGRAMMATICALLY VERIFIED)* | Unified `invoice_metadata` (`po_date`), `totals` (`pre_rounding_total`), `seller`, `buyer`, `line_items` keys across all 9 JSONs. |
| **Ground-Truth & GST Arithmetic** | **PASS** *(PROGRAMMATICALLY VERIFIED)* | `9/9` invoices reconcile `total_taxable_value + total_tax + other_charges + round_off == grand_total` via `Decimal` (`INV-09` `+0.28` round-off verified). |
| **Bounding-Box Accuracy (`field_locations`)** | **PASS** *(with 1 minor WARNING)* *(PROGRAMMATICALLY VERIFIED)* | `617/618` total validation checks passed (`600` boxes: `226` scalar + `374` line-item). `0` `seller.pan`->GSTIN collisions; `0` `invoice_date`->PO collisions. `1` minor crop-edge warning on `INV-08` P4 `seller.gstin` (`)` glyph edge overlap in `pdfplumber.crop`). |
| **Rotated (`INV-08` P4) & Landscape (`INV-08` P3)** | **PASS** *(PROGRAMMATICALLY VERIFIED + VISUALLY VERIFIED)* | Displayed dimensions (`841.89 x 595.28` pt), `/Rotate 90` on P4, and normalized coordinates verified via `pdfplumber.crop`. |
| **Digital / Scanned / Hybrid Preservation** | **PASS** *(PROGRAMMATICALLY VERIFIED)* | Digital PDFs retain selectable text; `INV-05`, `INV-06`, and `INV-07` P3/P5 retain `0` selectable chars @ `300.0 DPI`. |
| **Visual Inspection (`INV-07` P3/P5, `INV-09` P1/P2)** | **PASS** *(VISUALLY VERIFIED)* | Inspected 150 DPI `pdftoppm` PNGs: `INV-07` P3/P5 footers read `Page 3 of 5` and `Page 5 of 5`; `INV-09` shows `4,653.72` + `0.28` = `₹ 4,654.00`. |
| **PyMuPDF (`fitz`) Coordinate Parity** | **NOT VERIFIED** | `fitz` (PyMuPDF) is not installed in this VM. |
| **Tesseract Indic OCR (`hin`/`mar`/`guj`)** | **NOT VERIFIED** | Only `eng` and `osd` traineddata packs are installed in this VM. |

## 2. Remaining Limitations
1. **PyMuPDF (`fitz`) compatibility** is `NOT VERIFIED` in this environment.
2. **Tesseract Devanagari/Gujarati OCR** is `NOT VERIFIED` in this environment.
3. **Scanned-page bounding boxes** (`INV-05`, `INV-06`, `INV-07` P3/P5) are intentionally omitted.
4. **1 minor `pdfplumber.crop` glyph-edge overlap** on `INV-08` P4 `seller.gstin` where `)` sits adjacent to `9` on rotated text.
