# Multilingual Indian GST Invoice PDF Test Dataset (v1.1)

> **FICTIONAL DATA DISCLAIMER:** All company names, personal names, GSTINs, PANs, addresses, bank account numbers, IFSC codes, UPI IDs, email addresses, and phone numbers in this dataset are **100% fictional and synthetic**, created exclusively for software testing. Synthetic GSTINs follow the 15-character syntactic structure for parser testing but do **not** represent valid registered taxpayers.

## 1. What's New in v1.1 (Controlled Maintenance Release)
- **P0 Bounding-Box Fixes:** Replaced unbounded substring matching with field-aware exact-token and row-scoped localization, eliminating `seller_pan` -> `seller_gstin` collisions across all 6 digital/hybrid invoices and `invoice_date` -> `po_number` collisions in `INV-08.json`. Stripped trailing punctuation `)` from `INV-08` Page 4 GSTIN boxes.
- **P1 Expanded Field Coverage:** Expanded `field_locations` from 103 scalar boxes to **600** boxes covering invoice metadata, seller/buyer details, line-item rows (`sr_no`-indexed), totals, and bank/signatory fields on all digital pages.
- **P1 Schema Standardization:** Added explicit `"po_date": null` to `INV-01`–`INV-07` and `"pre_rounding_total"` across all 9 ground-truth JSONs.
- **P2 `INV-07` Scanned Footer Fix:** Updated `INV-07` Pages 3 and 5 rasterized footers from `Page 1 of 1` to `Page 3 of 5` and `Page 5 of 5` at 300 DPI without adding selectable text or OCR layers.
- **P2 `INV-09_rounding_test.pdf` Added:** Added a 2-page English digital invoice exercising a non-zero round-off (`+0.28` INR from `4,653.72` to `4,654.00`).
- **Original PDFs Preserved:** `INV-01` through `INV-06` and `INV-08` are byte-for-byte identical to v1.0.

## 2. File Structure
```text
test_data_v1.1/
|-- invoices/          (INV-01 .. INV-09, 25 pages total)
|-- ground_truth/      (INV-01.json .. INV-09.json)
|-- manifests/         (dataset_manifest.json, test_scenarios.md)
|-- generation/        (generate_dataset.py, requirements.txt, README.md)
|-- reports/           (correction_report.md, validation_report.md, file_hash_comparison.json)
|-- README.md
```

## 3. Bounding-Box Coordinate Contract
- **Origin & Format:** Top-left of the **displayed** page (post-`/Rotate` transformation), normalized `[x0, y0, x1, y1]` in `[0.0, 1.0]` with `x0 < x1`, `y0 < y1`.
- **Page Indexing:** 1-based (`1 .. page_count`).
- **Box Scope:** `value_only` (tight box around the field value, excluding labels and trailing punctuation).
- **Scanned-Page Limitation:** Scanned pages (`INV-05`, `INV-06`, and `INV-07` Pages 3 & 5) intentionally have no native PDF text bounding boxes.
