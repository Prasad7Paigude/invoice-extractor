# Invoice Intelligence

AI-powered invoice information extraction system (MVP, developed in phases).

## Current status

- **Phase 1:** FastAPI foundation, PDF validation/upload, native extraction.
- **Phase 2:** Tesseract OCR, per-page native/OCR decisions, multilingual OCR,
  unified word representation with normalized bounding boxes.
- **Phase 3:** Explicit Gemini-powered semantic extraction with structured
  output, Pydantic validation, ground-truth mapping and held-out evaluation.
- **Phase 4 (current):** Deterministic field-to-source matching and grounded
  bounding boxes, with automatic grounding after successful extraction.

**Not implemented:** frontend highlighting and the React frontend (Phase 5),
plus the unresolved Phase 3 quality remediation work documented in
`docs/extraction_quality_backlog.md`.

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
- Live inference is limited to the three held-out documents, collected by
  `collect_heldout_predictions.py`, then scored by `evaluate_heldout.py`.
- Metrics report explicit denominators: exact matches over non-null expected
  invoice fields, correct nulls over expected-null fields, row-exact and
  field-exact line-item matches keyed by `sr_no`, and decimal-exact monetary
  matches. Results are in `backend/.eval/` (gitignored).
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

## Known quality issues

Phase 3 extraction defects remain open and are tracked in
`docs/extraction_quality_backlog.md`: line-item row accuracy, invoice-field
accuracy, an evaluator denominator issue for `totals.total_tax`, and a preserved
100% monetary baseline. Phase 4 does not fix these; use grounding evidence to
diagnose them in a dedicated remediation task.

## Known limitations

- OCR noise and Indic/Gujarati recognition quality affect scanned inputs.
- Gemini may still miss or misread fields; no source grounding is applied yet.
- `reverse_charge` normalization is conservative and can remain `None`.
- Free-tier numeric quotas and per-key access are not statically guaranteed.
- Scanned-page bounding-box ground truth is absent from the dataset.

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

## Phase discipline

Phase 4 backend logic is unchanged. Frontend source mapping consumes the existing
`GroundingReport` contract and does not fabricate bounding boxes.
