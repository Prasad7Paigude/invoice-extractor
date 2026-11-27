# Dataset Correction Report (v1.0 → v1.1)

**Date:** 2026-11-27  
**Source Dataset:** `test_data/` (v1.0.0 — preserved 100% unmodified)  
**Corrected Dataset:** `test_data_v1.1/` (v1.1.0)

## 1. Corrected Defects
| Priority | Defect | Resolution | Affected Files |
|---|---|---|---|
| **P0 (Defect A)** | `seller_pan` matched inside `seller_gstin` due to unbounded `needle in txt` substring matching | Replaced with exact token matching (`clean_txt == pan`), excluding 15-char GSTINs | `INV-01.json`–`INV-04.json`, `INV-07.json`, `INV-08.json` |
| **P0 (Defect B)** | `invoice_date` (`2026-11-25`) matched inside `po_number` (`PO-2026-11-25-0808`) 5 times | Replaced with exact token matching (`clean_txt == invoice_date`), excluding PO numbers | `INV-08.json` |
| **P0 (Defect C)** | Trailing `)` included in `INV-08` Page 4 GSTIN bounding boxes | Added character-level punctuation trimming (`trim_word_punct`) | `INV-08.json` (1 minor crop-edge overlap warning remains on `seller.gstin` P4) |
| **P1 (Coverage)** | `field_locations` only covered 8 scalar fields (103 boxes total) | Expanded to **600 boxes** across metadata, seller/buyer, `sr_no`-indexed line items, totals, and bank/signatory on all digital pages | `INV-01.json`–`INV-04.json`, `INV-07.json`, `INV-08.json`, `INV-09.json` |
| **P1 (Schema)** | `invoice_metadata.po_date` present only in `INV-08.json`; `pre_rounding_total` absent | Standardized `"po_date": null` and `"pre_rounding_total"` across all 9 JSONs | `INV-01.json`–`INV-09.json` |
| **P2 (Footers)** | `INV-07` scanned Pages 3 and 5 displayed `Page 1 of 1` | Patched rasterized footer strips at 300 DPI to `Page 3 of 5` and `Page 5 of 5` with matching paper grain | `invoices/INV-07_multilingual_hybrid.pdf` |
| **P2 (Rounding)** | All 8 original invoices had `round_off = 0.00` | Added `INV-09_rounding_test.pdf` (`+0.28` INR round-off: `4,653.72` → `4,654.00`) | `invoices/INV-09_rounding_test.pdf`, `ground_truth/INV-09.json`, `manifests/*`, `README.md` |

## 2. Files Changed vs. Preserved
- **Unchanged PDFs (7, byte-for-byte identical SHA-256):** `INV-01` through `INV-06`, `INV-08`.
- **Modified PDF (1):** `INV-07_multilingual_hybrid.pdf` (only Pages 3 & 5 footer strips updated).
- **Added PDF (1):** `INV-09_rounding_test.pdf` (2 pages, English, digital).
- **Updated Metadata/Docs:** `ground_truth/INV-01.json`–`INV-09.json`, `manifests/dataset_manifest.json`, `manifests/test_scenarios.md`, `README.md`.

## 3. Skipped Corrections & Reasons
- **Scanned-page native text bounding boxes (`INV-05`, `INV-06`, `INV-07` Pages 3 & 5):** Intentionally skipped per Section 5.7 (OCR word-box generation is out of scope and native PDF text boxes do not exist on image-only pages).
- **Tesseract Indic OCR verification (`hin`, `mar`, `guj`):** Skipped because only `eng` and `osd` traineddata packs are installed in this VM.
