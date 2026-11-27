# Benchmark and Validation Report

This report documents the final comprehensive extraction benchmark, grounding evaluation, software tests, reliability remediation and public deployment verification. It uses only results already calculated and recorded in the repository. No new benchmark, Gemini inference or application change was performed for this document.

Authoritative sources:

- Aggregate and per-document metrics: `backend/.eval/run_20261127_224503/metrics.json`
- Methodology and dataset inventory: `backend/.eval/run_20261127_224503/dataset_inventory.json` and `methodology.md`
- Written interpretation: `docs/final_validation_report.md`
- Reliability results: `docs/final_remediation_report.md`

## A. Evaluation dataset

| Attribute | Seen dataset | Unseen dataset |
|---|---:|---:|
| Total PDF documents | 9 | 12 |
| Valid PDFs | 9 | 12 |
| Invalid PDFs | 0 | 0 |
| Digital documents | 6 | 9 |
| Scanned-only documents | 2 | 0 |
| Hybrid documents | 1 | 3 |
| Multilingual documents (manifest) | 6 | 3 |
| Documents with ground truth | 9 | 12 |
| Documents eligible for evaluation | 9 | 12 |

All 21 documents were valid and processed. No duplicate hashes or overlapping documents were identified between the seen and unseen groups. Both datasets are synthetic/fictional.

The unseen set is a held-out evaluation set, but its documents are structurally related variations of four seen reference invoices (three variations per reference). It therefore does **not** represent an independent real-world distribution, and the higher unseen scores must not be interpreted as learned generalization.

## B. Final benchmark results

One fresh Gemini prediction was generated per document: 9 seen + 12 unseen = 21 inferences, using the unmodified application pipeline. Differences are percentage points (pp).

| Metric | Seen dataset | Unseen dataset | Difference |
|---|---:|---:|---:|
| Invoice field exact match — raw | 312/393 = 79.39% | 482/529 = 91.12% | +11.73 pp |
| Invoice field exact match — normalized | 323/393 = 82.19% | 488/529 = 92.25% | +10.06 pp |
| Line-item field exact match — raw | 493/545 = 90.46% | 804/831 = 96.75% | +6.29 pp |
| Line-item field exact match — normalized | 504/545 = 92.48% | 817/831 = 98.32% | +5.84 pp |
| Complete row exact match — raw | 17/50 = 34.00% | 57/78 = 73.08% | +39.08 pp |
| Complete row exact match — normalized | 25/50 = 50.00% | 67/78 = 85.90% | +35.90 pp |
| Monetary exact match | 343/345 = 99.42% | 518/519 = 99.81% | +0.39 pp |
| Missing-field detection | 35/35 = 100% | 38/38 = 100% | 0 pp |
| Grounding coverage | 619/1337 = 46.30% | 934/1983 = 47.10% | +0.80 pp |

Interpretation of metrics:

- **Raw exact match** is strict comparison, with only the evaluator's already-documented handling (for example Decimal comparison for money).
- **Normalized exact match** applies field-specific normalization: whitespace/Unicode for descriptions, addresses, names and notes; Decimal normalization for money/rates. Identifiers do not undergo character substitution.
- **Complete-row exact match** requires the entire evaluated row to match and be associated with the correct item. It is not interchangeable with field-level accuracy.
- **Monetary exact match** is evaluated separately from other fields.
- **Missing-field detection** measures the evaluated explicitly-null cases, not every field that could theoretically be absent.
- **Grounding coverage** measures how many eligible extracted fields received a grounding match. It is not a correctness score.

No single composite accuracy score is presented. Individual metrics have different denominators and must be read separately.

## C. Per-document results

The machine-readable artifact `metrics.json` is used for per-document figures. The prose table in `docs/final_validation_report.md` conflicts with that artifact in 12 rows and its values do not sum to the authoritative aggregate; the artifact values do. This documentation discrepancy is recorded here rather than silently choosing a favorable number.

Normalized values below are taken directly from the artifact.

| Dataset | Invoice | Invoice fields | Line-item fields | Complete rows | Monetary | Outcome |
|---|---|---:|---:|---:|---:|---|
| Seen | INV-01 | 43/43 | 44/44 | 4/4 | 28/28 | Pass |
| Seen | INV-02 | 33/44 | 55/66 | 0/6 | 42/42 | Partial |
| Seen | INV-03 | 29/41 | 37/44 | 0/4 | 26/28 | Partial |
| Seen | INV-04 | 29/43 | 42/50 | 0/5 | 30/30 | Partial |
| Seen | INV-05 | 32/44 | 38/44 | 0/4 | 28/28 | Partial (scanned) |
| Seen | INV-06 | 34/44 | 39/44 | 1/4 | 28/28 | Partial (scanned) |
| Seen | INV-07 | 42/45 | 62/66 | 3/6 | 42/42 | Partial (hybrid) |
| Seen | INV-08 | 38/45 | 154/154 | 14/14 | 98/98 | Partial (complex) |
| Seen | INV-09 | 43/44 | 33/33 | 3/3 | 21/21 | Pass |
| Unseen | INV-10 | 43/43 | 44/44 | 4/4 | 28/28 | Pass |
| Unseen | INV-11 | 39/42 | 50/50 | 5/5 | 30/30 | Pass |
| Unseen | INV-12 | 39/43 | 32/33 | 2/3 | 21/21 | Pass |
| Unseen | INV-13 | 45/45 | 32/33 | 2/3 | 21/21 | Pass |
| Unseen | INV-14 | 42/44 | 33/33 | 3/3 | 21/21 | Pass |
| Unseen | INV-15 | 43/44 | 30/30 | 3/3 | 18/18 | Pass |
| Unseen | INV-16 | 39/45 | 152/154 | 13/14 | 97/98 | Partial |
| Unseen | INV-17 | 38/44 | 130/130 | 13/13 | 78/78 | Pass |
| Unseen | INV-18 | 38/45 | 132/132 | 12/12 | 84/84 | Pass |
| Unseen | INV-19 | 39/45 | 63/66 | 3/6 | 42/42 | Partial (hybrid) |
| Unseen | INV-20 | 41/44 | 57/60 | 3/6 | 36/36 | Partial (hybrid) |
| Unseen | INV-21 | 42/45 | 62/66 | 4/6 | 42/42 | Partial (hybrid) |

Observations already recorded in the final validation report: seen best INV-01 (100% across the three normalized metrics), seen weakest INV-04 (67.44% invoice fields, 84.00% line-item fields, 0% complete rows); unseen best INV-10 (100% across all three), with weaker examples INV-16 and the hybrid invoices INV-19–INV-21.

## D. Grounding and localization

| Measure | Seen | Unseen |
|---|---:|---:|
| Grounding coverage | 619/1337 = 46.30% | 934/1983 = 47.10% |
| Grounding statuses | matched 619, unmatched 248, ambiguous 199, not_found 271 | matched 934, unmatched 241, ambiguous 302, not_found 506 |
| Digital pages with annotated box GT, IoU ≥ 0.50 | 366/366 | 567/570 |
| Pre-raster scanned-page boxes, IoU ≥ 0.50 | not scored (no seen scanned box GT) | 47/63 |

Unseen pre-raster scanned-page mean IoU was approximately 0.604. Seen digital matched boxes had mean IoU approximately 0.732.

Intersection over Union (IoU) is the overlap between a predicted bounding box and an annotated box divided by their union; 0.50 is the reported threshold. Higher IoU means better spatial overlap, not that the extracted semantic value is correct.

Caveats:

- The unseen scanned-page figures are based on pre-raster scanned-page evidence, not independently re-derived native PDF boxes.
- Scanned ground-truth box coverage is incomplete.
- Seen scanned pages (INV-05, INV-06 and scanned pages of INV-07) have no box annotations; no coordinate accuracy is claimed there.
- Grounding coverage is partial and must not be presented as extraction accuracy.

## E. Software testing results

Latest verified results after reliability remediation:

| Component | Result |
|---|---|
| Backend test suite | **110 passed** |
| Frontend tests | **16 passed** (4 test files) |
| Frontend build | Successful |
| Frontend lint | 2 pre-existing warnings |
| Local end-to-end validation | 9/9 seen invoices |

The backend suite contains the previous 105 tests plus five new reliability tests. These tests do not validate every possible real-world invoice layout. Automated tests mock Gemini and do not consume API quota.

## F. Reliability remediation results

The reliability remediation was deployed after the extraction benchmark. It did not re-run or change extraction accuracy.

- Synchronous PDF/OCR, Gemini inference and grounding are offloaded through `run_in_threadpool`.
- Heavy uploads use one process-local non-blocking `anyio.Semaphore` slot; excess uploads receive HTTP 503 `upload_busy` with `Retry-After: 5`.
- Tesseract subprocess timeout: `OCR_TIMEOUT_SECONDS=120`; timeouts become structured errors, never partial successful results.
- Maximum OCR-required pages per upload: `MAX_OCR_PAGES_PER_UPLOAD=4`; heavier workloads receive HTTP 413 `ocr_workload_exceeded`.
- Digital PDFs remain supported up to the existing 30-page limit. OCR DPI remains 300. `OMP_THREAD_LIMIT=1` bounds Tesseract threading.

Local responsiveness:

| Measurement | Value |
|---|---:|
| Pre-fix health latency (2-page scanned) | up to 4.755 s |
| Post-fix local scanned upload, max health latency (27 samples) | 0.016 s |
| Controlled health requests during blocked upload | under 1 s |
| Local peak RSS, 2-page scanned PDF | 172 MB |
| Local peak RSS, 4-page scanned PDF | 203 MB |

Local measurements do not guarantee identical resource behavior on Render.

## G. Public deployment verification

| Check | Result |
|---|---|
| Health endpoint | HTTP 200; 0.25–0.406 s |
| Digital upload / extract / file | Successful; extraction returned 4 items with grounding; PDF byte-identical |
| Two-page scanned upload | HTTP 200; 59.84 s |
| Hybrid upload | HTTP 200; 41.59 s |
| Five-page scanned upload | HTTP 413 `ocr_workload_exceeded` |
| Concurrent uploads | first HTTP 200; second HTTP 503 `upload_busy` with `Retry-After` |
| Frontend | Loads with zero browser console errors |
| Repeated scanned upload with health polling | HTTP 502 and Render instance restart observed |

Render logs did not show an explicit OOM message, so the cause of the restart was not conclusively established. Earlier Gemini 503 responses are provider-side and distinct from application failures.

**Final acceptance decision: PASS WITH LIMITATIONS.** Core reliability fixes are deployed and verified. One residual operational risk remains: repeated OCR-heavy workloads can still restart the free-tier Render instance.

## H. Final assessment

- Monetary extraction is strong on these synthetic datasets (99.42% seen, 99.81% unseen) and should be treated as a preserved baseline, not a real-world guarantee.
- Individual line-item field accuracy is strong (90.46% raw seen, 96.75% raw unseen), but complete-row accuracy is materially lower (34.00% raw seen, 73.08% raw unseen).
- Grounding coverage is partial (≈46–47%) and is not a correctness score.
- The held-out set is structurally related to the seen references; it supports within-family evaluation only.
- The free-tier deployment has resource, cold-start and availability limitations.
- The application is suitable for a supervised academic or technical demonstration, not unattended production workloads.

No claim is made that every invoice type is supported or that all extracted fields are correct.

## I. Methodology and reproducibility

The evaluation workflow already recorded in the repository comprises:

- Ground-truth comparison with evaluator v2, which distinguishes expected-present fields, explicit-null fields and schema-absent fields read from the raw ground-truth JSON.
- Raw and field-specific normalized comparison reported separately.
- Field-level and row-level line-item evaluation, with row correctness requiring all evaluated fields of the row.
- Decimal-based monetary evaluation.
- Missing-field evaluation over explicitly-null annotated fields only.
- Grounding status reporting and IoU evaluation only where bounding-box ground truth exists.
- A fixed seen/unseen document split; unseen ground truth was read only after predictions were generated.

Scripts and artifacts are in `backend/scripts/` and `backend/.eval/run_20261127_224503/`. Running the collection scripts would perform fresh Gemini inference and is not part of this documentation task.
