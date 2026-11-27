# Test Scenarios Matrix (v2.0)

| Group | Reference | Invoices | Pages | Languages | Document Type | Primary Test Focus |
|---|---|---|---:|---|---|---|
| **A** | `INV-01` | `INV-10`, `INV-11`, `INV-12` | 2 each | English | Digital | Baseline scalar & line-item extraction, intra-state CGST+SGST (`INV-10`, `INV-12`) & inter-state IGST (`INV-11`). |
| **B** | `INV-09` | `INV-13`, `INV-14`, `INV-15` | 2 each | English | Digital | Non-zero round-off reconciliation: negative (`-0.14` in `INV-13`) and positive (`+0.12` in `INV-14`, `+0.19` in `INV-15`) with decimal rates & other charges. |
| **C** | `INV-08` | `INV-16`, `INV-17`, `INV-18` | 5 each | English | Digital | Complex multipage stress test: 12–14 items, 4 GST slabs, landscape Page 3, 90° rotated Page 4, repeated GSTINs/invoice numbers, semantic collisions. |
| **D** | `INV-07` | `INV-19`, `INV-20`, `INV-21` | 5 each | English, Hindi, Gujarati | Hybrid | Mixed digital (P1, P2, P4) + 300 DPI scanned Hindi (P3) & Gujarati (P5) with `Page X of 5` footers and zero hidden OCR text. |
