# Final Validation Report

Run directory: `backend/.eval/run_20261127_224503/` (timestamped; no prior artifact overwritten).

## 1. Executive summary

All 21 eligible synthetic invoices (9 seen, 12 unseen) were processed successfully with **one fresh Gemini inference each**, using the unmodified application pipeline. Backend tests (105) and frontend tests (16) pass; production build succeeds; local E2E passes for all seen invoices. Public deployment loads and serves health/docs/UI correctly, but extraction was intermittently unstable: 2 of 3 public extraction attempts returned HTTP 502 while Render logs showed Gemini 503 responses and instance restarts.

**Acceptance recommendation: PASS WITH LIMITATIONS.** Core functionality works and is demonstrable; the intermittent public extraction failure and documented dataset/evaluator limitations prevent an unqualified PASS.

## 2. Dataset inventory

| Attribute | Seen | Unseen |
|---|---:|---:|
| Total PDFs | 9 | 12 |
| Valid PDFs | 9 | 12 |
| Invalid PDFs | 0 | 0 |
| Digital | 6 | 9 |
| Scanned-only | 2 | 0 |
| Hybrid | 1 | 3 |
| Multilingual (manifest) | 6 | 3 |
| Ground-truth files | 9 | 12 |
| Eligible for evaluation | 9 | 12 |

No duplicate hashes and no document overlap between datasets. Both datasets are synthetic/fictional. Unseen invoices are documented structural variations of four seen references (3 each), so they are not an independent distribution. Unseen ground-truth contents were read only after predictions were generated.

## 3. Evaluation methodology

Evaluator v2 distinguishes expected-present, explicit-null and schema-absent fields. An evaluation-only adapter maps GT line-item keys `cgst/sgst/igst/cess` to canonical `*_amount` names; without it those amounts are dropped from denominators. Raw and field-specific normalized metrics are reported separately. Complete rows require all annotated present fields to match. Grounding IoU uses only pages with verified box annotations.

## 4–6. Results and aggregate comparison

| Metric | Seen | Unseen | Difference (pp) |
|---|---:|---:|---:|
| Invoice field (raw) | 312/393 = 79.39% | 482/529 = 91.12% | +11.73 |
| Invoice field (normalized) | 323/393 = 82.19% | 488/529 = 92.25% | +10.06 |
| Line-item field (raw) | 493/545 = 90.46% | 804/831 = 96.75% | +6.29 |
| Line-item field (normalized) | 504/545 = 92.48% | 817/831 = 98.32% | +5.84 |
| Complete row (raw) | 17/50 = 34.00% | 57/78 = 73.08% | +39.08 |
| Complete row (normalized) | 25/50 = 50.00% | 67/78 = 85.90% | +35.90 |
| Monetary | 343/345 = 99.42% | 518/519 = 99.81% | +0.39 |
| Missing-field detection | 35/35 = 100% | 38/38 = 100% | 0.00 |
| Grounding coverage | 619/1337 = 46.30% | 934/1983 = 47.10% | +0.80 |

Higher unseen scores reflect templated variations, not learning or real-world generalization.

## 7. Per-document metrics (normalized inv / LI / rows)

| Dataset | Invoice | Inv | LI | Rows | Monetary | Outcome |
|---|---|---:|---:|---:|---:|---|
| Seen | INV-01 | 43/43 | 44/44 | 4/4 | 28/28 | Pass |
| Seen | INV-02 | 31/44 | 55/66 | 0/6 | 42/42 | Partial |
| Seen | INV-03 | 30/41 | 37/44 | 0/4 | 26/28 | Partial |
| Seen | INV-04 | 29/43 | 42/50 | 0/5 | 30/30 | Partial |
| Seen | INV-05 | 33/44 | 38/44 | 0/4 | 28/28 | Partial (scanned) |
| Seen | INV-06 | 34/44 | 38/44 | 1/4 | 28/28 | Partial (scanned) |
| Seen | INV-07 | 42/45 | 57/66 | 0/6 | 42/42 | Partial (hybrid) |
| Seen | INV-08 | 37/45 | 149/154 | 9/14 | 98/98 | Partial (complex) |
| Seen | INV-09 | 41/44 | 33/33 | 3/3 | 21/21 | Pass |
| Unseen | INV-10 | 43/43 | 44/44 | 4/4 | 28/28 | Pass |
| Unseen | INV-11 | 39/42 | 50/50 | 5/5 | 30/30 | Pass |
| Unseen | INV-12 | 39/43 | 32/33 | 2/3 | 21/21 | Pass |
| Unseen | INV-13 | 45/45 | 32/33 | 2/3 | 21/21 | Pass |
| Unseen | INV-14 | 42/44 | 33/33 | 3/3 | 21/21 | Pass |
| Unseen | INV-15 | 43/44 | 30/30 | 3/3 | 18/18 | Pass |
| Unseen | INV-16 | 39/45 | 147/154 | 9/14 | 97/98 | Partial |
| Unseen | INV-17 | 38/44 | 130/130 | 13/13 | 78/78 | Pass |
| Unseen | INV-18 | 38/45 | 131/132 | 11/12 | 84/84 | Pass |
| Unseen | INV-19 | 39/45 | 59/66 | 1/6 | 42/42 | Partial (hybrid) |
| Unseen | INV-20 | 41/44 | 56/60 | 2/6 | 36/36 | Partial (hybrid) |
| Unseen | INV-21 | 39/45 | 60/66 | 2/6 | 42/42 | Partial (hybrid) |

## 8. Grounding results

Seen: matched 619, unmatched 248, ambiguous 199, not-found 271 (1337 fields). Unseen: matched 934, unmatched 241, ambiguous 302, not-found 506 (1983 fields). IoU ≥0.50: seen digital 366/366 (mean ≈0.732); unseen digital 567/570 (mean ≈0.728); unseen pre-raster scanned boxes 47/63 (mean ≈0.604). Seen scanned pages and INV-05/06 have no bbox ground truth and were not scored for coordinate accuracy. High IoU does not prove semantic correctness.

## 9–12. Validation observations

| Component | Tests performed | Passed | Failed | Status |
|---|---:|---:|---:|---|
| Backend suite | 105 pytest tests | 105 | 0 | Pass |
| API endpoints | health/upload/results/file/extract, OpenAPI, CORS | all expected | 0 local | Pass |
| PDF processing | 21 benchmark PDFs + validation fixtures | 21 | 0 | Pass |
| OCR | seen scanned/hybrid, unseen hybrid page methods | confirmed | 0 | Pass |
| Gemini integration | 21 local live calls; 3 public attempts | 21 local; 1 public | 2 public 502 | Degraded |
| Grounding | statuses + IoU where annotated | all computed | 0 | Pass with limitation |
| Frontend | 16 tests, build, lint, browser, responsive | 16/build/browser | 0 errors (2 lint warnings) | Pass |
| Local integration | 9-invoice E2E | 9 | 0 | Pass |
| Public deployment | health/CORS/docs/UI/upload/extract | partial | 2 extract 502 | Pass with defect |

## 13. Identified defects and findings

| Severity | Finding | Evidence |
|---|---|---|
| **High** | Public extraction intermittently fails with 502; Render logs show Gemini 503 and instance restarts. 2 of 3 public attempts failed. | Public API attempts; Render logs 17:28–17:31 |
| **High** | Historical evaluator silently dropped GT line-item `cgst/sgst/igst/cess` amounts from denominators. | GT key inspection; evaluation-only adapter needed |
| **Medium** | Unseen set is structural variations of seen references; not independent distribution. | `unseen_data/README.md`, manifest `reference_id` |
| **Medium** | Seen scanned pages lack bbox ground truth; no coordinate accuracy claim possible there. | Seen GT `field_locations` |
| **Medium** | Unseen pre-raster scanned boxes have lower IoU (mean ≈0.604) than native boxes. | Grounding metrics |
| **Low** | Frontend lint has 2 pre-existing warnings and one chunk-size warning. | `npm run lint`, `npm run build` |
| **Informational** | Public storage is ephemeral; free Render cold starts and process-local rate limits are documented limitations. | Deployment docs |

No application code, prompt, schema, extraction or matching logic was changed in this phase.

## 14. Remaining limitations

Synthetic data only; no real-world accuracy claim. Public rate limits are best-effort and process-local. Free-tier quota/cold-start variability remains. Extraction defects in the quality backlog remain open. Grounding does not prove semantic correctness.

## 15. README changes

Added live links, final benchmark matrix, per-document summary, validation summary, and grounding caveats; preserved architecture, setup, API, deployment and known-issue sections. Historical results are explicitly separated.

## 16. Overall acceptance recommendation

**PASS WITH LIMITATIONS.** The system is ready for a supervised academic demonstration with the intermittent public extraction failure disclosed. It is not yet ready for unattended production use.
