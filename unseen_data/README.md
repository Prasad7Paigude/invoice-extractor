# Synthetic Multilingual Indian GST Invoice Dataset (v2.0)

> **FICTIONAL DATA DISCLAIMER:** All company names, GSTINs, PANs, addresses, bank account numbers, IFSC codes, UPI IDs, email addresses, and phone numbers in this dataset are **100% fictional and synthetic**, created exclusively for software testing.

## 1. Overview
Dataset **v2.0** provides **12 new invoices (42 total pages)** built as structurally faithful variations of four `v1.1` reference invoices (3 variations per reference):
- **Group A (`INV-10`, `INV-11`, `INV-12` ← `INV-01`):** 2-page English digital baseline invoices (intra-state & inter-state).
- **Group B (`INV-13`, `INV-14`, `INV-15` ← `INV-09`):** 2-page English digital invoices exercising negative (`-0.14`) and positive (`+0.12`, `+0.19`) non-zero round-off adjustments.
- **Group C (`INV-16`, `INV-17`, `INV-18` ← `INV-08`):** 5-page English digital complex multipage invoices with 12–14 items, 4 GST slabs (`5%`, `12%`, `18%`, `28%`), A4 landscape Page 3, 90° rotated Page 4, repeated GSTINs/invoice numbers, and semantic collisions.
- **Group D (`INV-19`, `INV-20`, `INV-21` ← `INV-07`):** 5-page multilingual hybrid invoices (Pages 1, 2, 4 digital English; Page 3 scanned 300 DPI Hindi; Page 5 scanned 300 DPI Gujarati).

## 2. Bounding-Box Coordinate Contract
- **Origin & Format:** Top-left of the displayed page (post-`/Rotate` transformation), normalized `[x0, y0, x1, y1]` in `[0.0, 1.0]`, `x0 < x1`, `y0 < y1`, 1-based page indexing, `value_only` scope.
- **Scanned Pages (`INV-19`–`INV-21` Pages 3 & 5):** Pre-rasterization normalized bounding boxes (`source: "pre_raster_300dpi_verified"`) are recorded for visible text, subject to ±0.40° scan skew.
