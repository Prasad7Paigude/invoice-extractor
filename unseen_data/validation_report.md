# Validation Report — GST Invoice Dataset v2.0

**Date:** 2026-11-27  
**Dataset:** `test_data/v2.0/` (12 invoices, 42 total pages, 12 ground-truth JSONs)

## 1. Executive Summary
| Category | Status | Summary |
|---|---|---|
| **A. Structural & Page Classification** | **PASS** | 12/12 PDFs open cleanly; exact page counts (42 pages), landscape P3 & 90°-rotated P4 (`INV-16`–`18`), hybrid P1,2,4 digital + P3,5 300 DPI scanned (`INV-19`–`21`). |
| **B. Visual Inspection** | **PASS** | Rendered PNGs inspected across Groups A–D (`INV-10`, `INV-13`, `INV-16` P3/P4, `INV-19` P3/P5); zero clipping, overlap, or missing-glyph boxes. |
| **C. Ground-Truth & Bounding Boxes** | **PASS** *(3 minor warnings)* | `1,264/1,264` bounding boxes valid in `[0.0, 1.0]`; 0 `seller.pan`→GSTIN or `invoice_date`→PO collisions; 3 minor `)` edge-touching crop warnings on rotated P4 (`INV-16`–`18`). |
| **D. Financial Reconciliation (`Decimal`)** | **PASS** | 12/12 invoices reconcile `Taxable + Total Tax + Other Charges + Round Off == Grand Total`; `INV-13` (`-0.14`), `INV-14` (`+0.12`), `INV-15` (`+0.19`) exercise non-zero round-off. |
| **E. Integrity & Immutability** | **PASS** | All 49 baseline files in `v1.0` & `v1.1` verified 100% immutable via SHA-256; all 12 v2.0 invoices have distinct sellers, buyers, GSTINs, PANs, invoice numbers, and totals. |
| **PyMuPDF / Tesseract Indic OCR** | **NOT VERIFIED** | `fitz` (PyMuPDF) and Tesseract `hin`/`mar`/`guj` traineddata are absent in this VM. |

## 2. Reference-to-Generated Mapping & Financial Reconciliation
| ID | Ref | Pages | Languages | Type | Tax Mode | Pre-Round (INR) | Round-Off | Grand Total (INR) | Status |
|---|---|---:|---|---|---|---:|---:|---:|---|
| INV-10 | INV-01 | 2 | English | digital | CGST_SGST | 101952.00 | +0.00 | 101952.00 | PASS |
| INV-11 | INV-01 | 2 | English | digital | IGST | 177590.00 | +0.00 | 177590.00 | PASS |
| INV-12 | INV-01 | 2 | English | digital | CGST_SGST | 115876.00 | +0.00 | 115876.00 | PASS |
| INV-13 | INV-09 | 2 | English | digital | CGST_SGST | 10088.14 | -0.14 | 10088.00 | PASS |
| INV-14 | INV-09 | 2 | English | digital | CGST_SGST | 7901.88 | +0.12 | 7902.00 | PASS |
| INV-15 | INV-09 | 2 | English | digital | IGST | 14018.81 | +0.19 | 14019.00 | PASS |
| INV-16 | INV-08 | 5 | English | digital | CGST_SGST | 1187309.00 | +0.00 | 1187309.00 | PASS |
| INV-17 | INV-08 | 5 | English | digital | IGST | 1162948.50 | +0.50 | 1162949.00 | PASS |
| INV-18 | INV-08 | 5 | English | digital | CGST_SGST | 1472836.00 | +0.00 | 1472836.00 | PASS |
| INV-19 | INV-07 | 5 | English, Hindi, Gujarati | hybrid | CGST_SGST | 297374.00 | +0.00 | 297374.00 | PASS |
| INV-20 | INV-07 | 5 | English, Hindi, Gujarati | hybrid | IGST | 238711.00 | +0.00 | 238711.00 | PASS |
| INV-21 | INV-07 | 5 | English, Hindi, Gujarati | hybrid | CGST_SGST | 297844.00 | +0.00 | 297844.00 | PASS |

## 3. SHA-256 Integrity Hashes (Abbreviated)
| PDF File | PDF SHA-256 (prefix) | Ground-Truth File | JSON SHA-256 (prefix) |
|---|---|---|---|
| `invoices/INV-10_english_digital.pdf` | `03c27c789c9d3e5e...` | `ground_truth/INV-10.json` | `83bafde526372240...` |
| `invoices/INV-11_english_digital.pdf` | `902d99792dc21f57...` | `ground_truth/INV-11.json` | `ca05320ec038da3e...` |
| `invoices/INV-12_english_digital.pdf` | `c8c6512ae967e772...` | `ground_truth/INV-12.json` | `b2dc6a6977b6c05b...` |
| `invoices/INV-13_rounding_test.pdf` | `c387c0f77d6f60f9...` | `ground_truth/INV-13.json` | `1120df2846e94e2a...` |
| `invoices/INV-14_rounding_test.pdf` | `793b09aa4ca23ef6...` | `ground_truth/INV-14.json` | `2cb9bebd7fcccd4f...` |
| `invoices/INV-15_rounding_test.pdf` | `54ae0b66bc12e9ee...` | `ground_truth/INV-15.json` | `4688ff28b3bac9d0...` |
| `invoices/INV-16_complex_multipage.pdf` | `f396587f5834e281...` | `ground_truth/INV-16.json` | `767323d9b82aba81...` |
| `invoices/INV-17_complex_multipage.pdf` | `fabc19f1f4d67315...` | `ground_truth/INV-17.json` | `16ecdf294e1850a6...` |
| `invoices/INV-18_complex_multipage.pdf` | `642fc56a5941aa10...` | `ground_truth/INV-18.json` | `c0a0dc1eb4296293...` |
| `invoices/INV-19_multilingual_hybrid.pdf` | `aa4df5665c28999a...` | `ground_truth/INV-19.json` | `5bb0c1d7538c9333...` |
| `invoices/INV-20_multilingual_hybrid.pdf` | `383bf7eeaee6cfed...` | `ground_truth/INV-20.json` | `d921bc15409614a7...` |
| `invoices/INV-21_multilingual_hybrid.pdf` | `3fd9540690a13b87...` | `ground_truth/INV-21.json` | `10e5a194fdc11ef6...` |

## 4. Known Limitations
1. **PyMuPDF (`fitz`)** coordinate parity and **Tesseract Indic OCR (`hin`, `mar`, `guj`)** are `NOT VERIFIED` in this VM.
2. **Scanned-page bounding boxes** (`INV-19`–`INV-21` P3 & P5) are pre-rasterization coordinates (`pre_raster_300dpi_verified`), subject to ±0.40° scan skew.
3. **3 minor `pdfplumber.crop` edge overlaps** where `)` touches the final digit on rotated Page 4 (`INV-16` `buyer.gstin`, `INV-17` `seller.gstin`, `INV-18` `buyer.gstin`).
