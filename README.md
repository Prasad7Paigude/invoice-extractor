# Invoice Intelligence

AI-powered invoice information extraction system (MVP, developed in phases).

## Current status

- **Phase 1:** FastAPI foundation, PDF validation/upload, native extraction.
- **Phase 2:** Tesseract OCR, per-page native/OCR decisions, multilingual OCR,
  unified word representation with normalized bounding boxes.
- **Phase 3:** Explicit Gemini-powered semantic extraction with structured
  output, Pydantic validation, ground-truth mapping and held-out evaluation.
- **Phase 4:** Deterministic field-to-source matching and grounded bounding
  boxes, with automatic grounding after successful extraction.
- **Phase 6 (current):** Evidence-driven extraction-quality remediation:
  evaluator v2 (raw/normalized metrics, three annotation states), prompt v2
  (OCR uncertainty markers + field guidance), conservative identifier handling.

Phase 5 frontend work is running in parallel and is protected. No frontend file
or API response contract was changed in Phase 6. Remaining quality defects are
tracked in `docs/extraction_quality_backlog.md` with raw and normalized results.

## Prerequisites

- Windows 11, Python 3.12.10, Node.js 22.23.4 (frontend only)
- Virtual environment: `backend\.venv\`
- Tesseract 5.4.0 at `C:\Program Files\Tesseract-OCR\tesseract.exe`
- Writable tessdata: `C:\Users\prasa\AppData\Local\Tesseract-OCR\tessdata`
- `GEMINI_API_KEY` in the root `.env` (backend-only; never printed or returned)

## Commands (tested on this machine)

From the project root:

```powershell
# Start backend
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend --host 127.0.0.1 --port 8000

# Full test suite (all Gemini calls mocked)
backend\.venv\Scripts\python.exe -m pytest backend\tests -q

# Generate Phase 1/2 fixtures
backend\.venv\Scripts\python.exe backend\tests\fixtures\generate_fixtures.py

# Live held-out prediction collection (3 explicit Gemini calls)
backend\.venv\Scripts\python.exe backend\scripts\collect_heldout_predictions.py

# Evaluate those predictions against original ground truth
backend\.venv\Scripts\python.exe backend\scripts\evaluate_heldout.py

# Evaluate Phase 4 grounding (development oracle values + held-out coverage)
backend\.venv\Scripts\python.exe backend\scripts\evaluate_grounding.py
```

Dependencies are pinned in `backend\requirements.txt`; reinstall only if the
venv is broken. No new packages were added in Phase 3.

## API endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | Liveness |
| POST | `/api/invoices/upload` | Multipart `file`; optional `?ocr_language=eng+hin` |
| POST | `/api/invoices/{id}/extract` | **Explicit** Gemini extraction + automatic source grounding; optional `?model=...` |
| GET | `/api/invoices/{id}/results` | Phase 2 result plus `extraction_status`, `semantic_extraction`, `grounding` |
| GET | `/api/invoices/{id}/file` | Byte-identical original PDF |

Uploading never invokes Gemini. Repeated extraction requests return the stored
result without a second inference call. Unknown IDs return 404.

### Gemini error codes

| Error | HTTP | `error_code` |
|---|---|---|
| Missing/invalid API configuration | 500 | `gemini_configuration_error` |
| Gemini rate limit (bounded retry first) | 429 | `gemini_rate_limit` |
| Gemini timeout | 504 | `gemini_timeout` |
| Upstream Gemini failure | 502 | `gemini_upstream_error` |
| Unparseable / invalid model output | 422 | `gemini_invalid_output` |

### Upload limits

20 MB / 30 pages. Up to 300 DPI OCR is used only for pages with images and weak
native text.

## Gemini integration

- SDK: official `google-genai`, using `client.interactions.create(...)` with
  `response_format` structured output and a Pydantic-generated JSON Schema.
- Model: `GEMINI_MODEL`, default `gemini-3.5-flash-lite`. Official model docs list
  Free Tier input/output as "Free of charge" and structured outputs as supported;
  the configured key lists the model. Numeric free-tier quotas are not published
  statically and are not guaranteed — verify in AI Studio. No paid fallback.
- Timeouts/retries: `GEMINI_TIMEOUT_SECONDS` (90) and `GEMINI_MAX_RETRIES` (2).
  Only rate-limit, timeout and transient upstream errors are retried, with
  exponential backoff capped at 4 s. Invalid requests and schema errors are not
  retried.
- The API key is read only inside `app/services/gemini_service.py`; it is never
  logged or exposed through an endpoint.

### What is sent to Gemini

Only Phase 2 output: words grouped by page, in page order, with word text,
normalized `[x1,y1,x2,y2]`, word index, source (`native`/`ocr`) and page
dimensions/rotation. The prompt is versioned (`invoice-extraction-v1`) in
`app/services/gemini_prompt.py`. Original PDF bytes, ground-truth JSON and
bounding-box annotations are **never** sent. Bounding boxes are layout context
only; Phase 4 will perform source matching.

## Structured schema

`backend/app/schemas/extraction.py` defines:

- `invoice_metadata`: number, dates, PO fields, type, currency, place of supply,
  reverse charge (original text) + backend-derived `reverse_charge_normalized`.
- `seller` / `buyer`: names, addresses, GSTIN, PAN, state/code, email, phone.
- `line_items`: serial number, description, HSN/SAC, quantity, unit, rate,
  discount, taxable value, tax rate, per-tax rates/amounts, total.
- `tax_details`: mode, CGST/SGST/IGST/Cess totals, total tax.
- `totals`: subtotal, taxable value, other charges, pre-rounding total, round-off,
  grand total, language-keyed amount in words.
- `additional_information`: bank, account, IFSC, UPI, terms, notes, signatory.

Monetary values and rates are **decimal strings**, validated and comma/percent-
normalized by Pydantic; no binary floating-point arithmetic is used. Missing
values are `null`, never invented.

## Ground-truth mapping decisions

`backend/app/evaluation/gt_mapping.py` is the documented adapter (original JSON
files are never changed):

- GT `taxable_value` and `tax_rate` are adopted as canonical names; the earlier
  planned `taxable_amount` / `tax_percentage` names are deliberately not used.
- `amount_in_words` (language-keyed object) is flattened to
  `totals.amount_in_words.<lang>` for comparison.
- `reverse_charge` multilingual text is preserved verbatim; a conservative
  normalized boolean is derived (`false` for "No"/"नहीं"/"नाही", `true` for
  "Yes"/"हाँ"/"हां"), otherwise `None`.
- Numeric GT values become exact decimal strings through the same validators.
- PO, bank, IFSC, UPI and signatory fields map one-to-one.

## Source grounding (Phase 4)

`app/services/matching_service.py` matches each extracted field to actual Phase 2
words. No Gemini call, PDF re-extraction, or ground-truth lookup occurs during
matching. The semantic extraction is never modified.

**Statuses:** `matched` (reliable word evidence), `unmatched` (value exists but no
reliable source match), `ambiguous` (multiple plausible matches), `not_found`
(semantic value is null). `unmatched`, `ambiguous` and `not_found` fields keep
their original semantic value and have **no** bounding box.

**Methods:** exact identifier matching (GSTIN, PAN, invoice/PO numbers, HSN/SAC,
IFSC, account/UPI — no aggressive normalization), `Decimal` numeric matching with
commas/currency/percent tolerance, whitespace/punctuation-normalized multi-word
matching (including multi-line sequences), and row-scoped line-item matching that
limits each field to the matched description row to prevent cross-row association.
Indic scripts are matched as original Unicode; no transliteration or translation.

**Coordinates:** normalized `[x1,y1,x2,y2]` in 0–1 relative to the visible page,
1-based `page`, built by taking the union of the actual matched word boxes.
Repeated equally-scored candidates produce `ambiguous`, never a guessed box.

**API response additions:** `ExtractionResponse.grounding` and
`UploadResponse.grounding` contain `fields` keyed by canonical path (for example
`seller.gstin`, `line_items.1.rate`), each with `value`, `page`, `bbox`, `status`,
`method`, `matched_text`, and `candidates`, plus a status `summary`. Repeated
extraction requests reuse the stored extraction and compute grounding at most
once.

## Evaluation methodology

Dataset: `test_data_v1.1/` (9 fictional PDFs, 25 pages, 9 GT JSONs, 50 line items).

- **Development documents** (schema/prompt validation): INV-01, INV-02, INV-03,
  INV-04, INV-06, INV-09.
- **Held-out documents** (no GT used for prompt tuning): INV-05 (scanned),
  INV-07 (hybrid), INV-08 (complex digital).
- Automated pytest never calls Gemini; all service/endpoint tests use mocked
  structured responses.
- Live inference is bounded: development predictions via
  `collect_dev_predictions.py` (6 documents), and one final held-out run via
  `collect_heldout_predictions.py` (3 documents), scored by `evaluate_heldout.py`.
- **Evaluator v2** reads raw GT keys and distinguishes expected-present,
  explicitly-null and schema-absent fields; schema-absent fields are excluded
  from denominators. It reports raw exact and field-specific normalized exact
  metrics separately. Free text (descriptions, addresses, names, notes) uses
  Unicode/whitespace normalization; identifiers and monetary values do not get
  character substitution. Results are in `backend/.eval/` (gitignored).
- **Grounding evaluation:** `evaluate_grounding.py` uses ground-truth *values* as
  oracle semantic fields on development documents INV-01/02/03/04/09, which have
  verified digital-page boxes, and measures IoU against the annotated boxes.
  Held-out coverage (INV-05 scanned, INV-07 hybrid, INV-08 complex digital) is
  reported from stored Phase 3 predictions; no held-out result was used to tune
  matching thresholds.
- Scanned pages in INV-05/06 and INV-07 P3/P5 have **no** verified bounding-box
  ground truth. Matches there are reported as unvalidated coverage, never as
  coordinate accuracy.
- Nine synthetic invoices do **not** establish real-world production accuracy.

## Live application

- Frontend: https://frontend-seven-theta-mzkz40z8gx.vercel.app
- Backend: https://invoice-extractor-api-3i3f.onrender.com
- API docs: https://invoice-extractor-api-3i3f.onrender.com/docs

## Final benchmark results (fresh run 20261127_224503)

Historical results are preserved in `backend/.eval/run_20261127_215630/` and are **not** reused below. These values come from one fresh Gemini prediction per document: **9 seen + 12 unseen = 21 inferences**. Both datasets are synthetic; the unseen invoices are documented structural variations of seen references, so this is not an independent-distribution benchmark.

| Metric | Seen | Unseen | Difference (pp) |
|---|---:|---:|---:|
| Invoice-field accuracy (raw) | 312/393 = 79.39% | 482/529 = 91.12% | +11.73 |
| Invoice-field accuracy (normalized) | 323/393 = 82.19% | 488/529 = 92.25% | +10.06 |
| Line-item field accuracy (raw) | 493/545 = 90.46% | 804/831 = 96.75% | +6.29 |
| Line-item field accuracy (normalized) | 504/545 = 92.48% | 817/831 = 98.32% | +5.84 |
| Complete-row accuracy (raw) | 17/50 = 34.00% | 57/78 = 73.08% | +39.08 |
| Complete-row accuracy (normalized) | 25/50 = 50.00% | 67/78 = 85.90% | +35.90 |
| Monetary accuracy | 343/345 = 99.42% | 518/519 = 99.81% | +0.39 |
| Missing-field detection | 35/35 = 100% | 38/38 = 100% | 0.00 |
| Grounding coverage | 619/1337 = 46.30% | 934/1983 = 47.10% | +0.80 |

Higher unseen scores likely reflect the variation set's simpler/templated structure and fewer scanned-only documents, not model learning. Do not interpret them as real-world generalization.

### Per-document summary (normalized invoice / line-item / complete-row)

| Dataset | Documents | Range |
|---|---:|---|
| Seen | 9 | INV-01 100/100/100% … INV-04 67.44/84.00/0% |
| Unseen | 12 | INV-10 100/100/100% … INV-19 86.67/95.45/50% |

Full per-document metrics, rankings, grounding IoU, timings and raw predictions are in `backend/.eval/run_20261127_224503/`.

### Validation summary

- Backend: **105 passed** (existing suite, unchanged).
- Frontend: 4 test files / **16 tests passed**; production build succeeded; lint reported 2 pre-existing warnings.
- Local integration: all 9 seen invoices passed upload → process → extract → results → file.
- Public deployment: health, CORS, docs and UI load passed; upload succeeded; public extraction succeeded on retry but **2 of 3 attempts returned 502** with Gemini 503s and Render restarts in logs (High-severity intermittent defect, documented in `docs/final_validation_report.md`).
- Backend bundle contains no Gemini credential; frontend build contains no API key.

Grounding IoU is reported only where ground truth exists: seen digital pages (366/366 matched boxes ≥0.50, mean ≈0.732); unseen digital pages (567/570 ≥0.50); unseen hybrid pre-raster scanned boxes (47/63 ≥0.50, mean ≈0.604). IoU is **not** extraction accuracy.

## Known quality issues

Statuses and evidence are in `docs/extraction_quality_backlog.md`. Phase 6
verified-fixed the missing-field denominator (9/9 held-out, 26/26 development),
preserved the 100% monetary baseline (120/120 held-out), and partially fixed
invoice-field accuracy (107/134 raw, 110/134 normalized held-out) and line-item
accuracy (196/216 raw, 205/216 normalized). Raw complete-row accuracy remains
9/24 (37.5%); normalized complete-row accuracy is 17/24 (70.83%). Indic/Gujarati
free text and scanned identifiers remain unresolved. A rejected prompt v3 was
reverted using development evidence before held-out validation.

## Reliability and resource policy

PDF/OCR work is executed with `starlette.concurrency.run_in_threadpool`, so the single Uvicorn event loop stays free for `/api/health` and other lightweight requests. Heavy uploads share one process-local `anyio.Semaphore`; excess uploads receive HTTP 503 `upload_busy` with `Retry-After: 5`. This is best-effort and process-local, not distributed protection.

Tesseract has an explicit `OCR_TIMEOUT_SECONDS=120` subprocess timeout; timeouts become structured `OCRProcessingError` responses and never produce partial successful results. Before OCR begins, each upload is preflighted for the number of pages needing OCR; `MAX_OCR_PAGES_PER_UPLOAD=4` rejects heavier documents with HTTP 413 `ocr_workload_exceeded` without skipping any scanned page. A 30-page **digital** PDF is still allowed; a 30-page **scanned** PDF is not. The cap is conservative: local peak RSS was 172 MB for 2 scanned pages and 203 MB for 4 scanned pages, against roughly 512 MB on Render. OCR DPI and language support are unchanged. `OMP_THREAD_LIMIT=1` bounds Tesseract threading in the container.

Gemini inference is also offloaded to a worker thread; provider 503s remain mapped to structured errors, and extraction remains idempotent.

## Known limitations

- OCR noise and Indic/Gujarati recognition quality affect scanned inputs.
- Gemini may still miss or misread fields; Phase 4 source grounding reports
  evidence but does not prove semantic correctness.
- `reverse_charge` normalization is conservative and can remain `None`.
- Free-tier numeric quotas and per-key access are not statically guaranteed.
- Scanned-page bounding-box ground truth is absent from the dataset.
- Scanned PDFs needing more than 4 OCR pages are rejected on the free instance; extraction quality is not reduced, but heavy scanned documents are unsupported there.
- Public extraction can still fail when Gemini returns 503; that is an external provider failure, not an application crash.

## Phase 5 frontend (parallel implementation)

A React + TypeScript + Vite frontend now lives in `frontend/`.

Install and run:

```powershell
cd frontend
npm install
npm run dev
```

The dev server runs on `http://localhost:5173` and proxies `/api` to the backend at
`http://127.0.0.1:8000`. Start the backend first.

Build for production:

```powershell
cd frontend
npm run build
```

Run frontend tests:

```powershell
cd frontend
npm run test
```

Add to `frontend/package.json` scripts if missing: `"test": "vitest run"`.

Frontend environment variables (see `frontend/.env.example`):
- `VITE_API_BASE_URL` (default `/api`)
- `VITE_MAX_UPLOAD_MB` (default `20`, must match backend `MAX_UPLOAD_MB`)

## Deployment

GitHub: https://github.com/Prasad7Paigude/invoice-extractor.git (`main`, public).
Full setup for Render (Docker, Tesseract languages, env vars), Vercel (Vite build,
`VITE_API_BASE_URL`), free-tier limits, and verification commands is in
`docs/deployment.md`. No secret is committed or sent to the frontend.

## Phase discipline

Phase 4 backend logic is unchanged. Frontend source mapping consumes the existing
`GroundingReport` contract and does not fabricate bounding boxes.
