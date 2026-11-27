# Invoice Intelligence

**For testing, use invoices from `D:\Desktop\Projects\Invoice Data Extractor\invoice-extractor\unseen_data\invoices`.**

Invoice Intelligence is an AI-powered document intelligence application for extracting structured information from multilingual Indian GST invoices in PDF format. It combines deterministic PDF/OCR processing with Gemini-based semantic extraction and source grounding, then presents the results in a React review interface with PDF highlighting.

The application is an MVP intended for a supervised technical demonstration, not for unattended production use.

## A. Core workflow

1. **PDF upload and validation** — the browser uploads a PDF; the backend validates the signature, file size (20 MB), page count (30), encryption and basic structure.
2. **Page-level native text extraction and OCR** — PyMuPDF extracts selectable text and word boxes; pages with images and insufficient native text are rendered and processed with Tesseract OCR.
3. **Semantic extraction with Gemini** — only after an explicit extraction request. Gemini receives page-grouped words, not the original PDF bytes or ground truth, and returns structured output validated by Pydantic.
4. **Structured invoice data** — metadata, seller, buyer, line items, tax details, totals and additional fields are returned with decimal-string monetary values and explicit nulls.
5. **Source grounding** — a deterministic matcher associates extracted values with actual source words and returns normalized bounding boxes and grounding statuses.
6. **Interactive frontend review** — the reviewer browses the PDF, clicks extracted fields, navigates to the source page and sees a highlight when a reliable match exists.

**Important:** uploading a PDF performs PDF validation, native extraction and any required OCR. It does **not** call Gemini. Gemini inference happens only when the user explicitly requests extraction. Grounding runs automatically after a successful extraction.

## B. Live application

- **Frontend:** https://frontend-seven-theta-mzkz40z8gx.vercel.app
- **Backend API:** https://invoice-extractor-api-3i3f.onrender.com
- **API documentation:** https://invoice-extractor-api-3i3f.onrender.com/docs

The application is publicly accessible without login. The backend runs on Render's free tier and is subject to cold starts, limited resources and availability constraints. Repeated OCR-heavy uploads can still restart the free-tier Render instance. This public deployment is not production-grade or highly available.

## C. Features

Implemented and verified capabilities:

- PDF upload with signature, size, page-count, encryption and corruption validation.
- Native PDF text and word-level extraction using PyMuPDF.
- OCR fallback for image-only pages using Tesseract.
- Per-page classification as `native`, `ocr` or `none`.
- Multilingual OCR language configuration (`eng+hin`, `eng+mar`, `eng+hin+guj`, and other installed codes).
- Gemini structured invoice extraction through the official Google Gen AI SDK.
- Structured invoice metadata, seller and buyer details, line items, tax details, totals and additional information.
- Decimal-string monetary values, explicit nulls and Pydantic validation.
- Source-grounding statuses: `matched`, `unmatched`, `ambiguous`, `not_found`.
- Word-level normalized bounding boxes and PDF highlighting.
- React interface for reviewing extracted information and selecting fields.
- Structured API errors with stable `error_code` values.
- Process-local upload concurrency protection, Tesseract timeout and OCR workload limits.

Unsupported or unverified capabilities are not claimed. There is no authentication, database, persistent storage, export pipeline, multi-worker deployment or paid infrastructure.

## D. Architecture

```mermaid
flowchart LR
    A[Reviewer browser] --> B[Vercel: React + Vite frontend]
    B -->|REST /api| C[Render: FastAPI backend]
    C --> D[PyMuPDF: PDF and word extraction]
    C --> E[Tesseract OCR: image pages]
    C --> F[In-memory registry and temporary files]
    C --> G[Gemini Flash: structured extraction]
    C --> H[Matching service: field-to-source grounding]
    H --> I[Normalized word boxes]
    B --> J[PDF viewer and highlight overlay]
    C -->|extraction + grounding JSON| B
```

- **Frontend** (`frontend/`): React 19, TypeScript, Vite 8, Tailwind CSS 4, Axios, react-pdf/pdfjs-dist. It owns upload UI, PDF viewing, field rendering, selection and highlight rendering.
- **Backend** (`backend/app/`): FastAPI application, REST routes, Pydantic schemas, centralized configuration and structured exception handling.
- **PDF/OCR**: PyMuPDF reads pages, text and word boxes. Tesseract processes pages that need OCR. Extracted words share one representation with normalized `[x1,y1,x2,y2]` coordinates.
- **AI/LLM**: `google-genai` calls a configured Gemini Flash model (default `gemini-3.5-flash-lite`) with structured output. The API key remains backend-only.
- **Grounding**: `matching_service.py` matches semantic values to source words; it does not call Gemini, modify extracted values or fabricate boxes.
- **Storage**: an in-memory document registry and temporary local files. No database or persistent disk is used.
- **Deployment**: Vercel serves the static frontend; Render runs a single Dockerized Uvicorn worker for the backend.

The extraction response contains semantic fields and a separate `grounding` report. A matched box is evidence of a source-token match, not proof that the semantic value is correct.

## E. Technology stack

Versions are taken from repository configuration (`backend/requirements.txt`, `frontend/package.json`, `Dockerfile`). Frontend dependencies use declared semver ranges.

| Area | Technologies |
|---|---|
| Frontend | React `^19.3.1`, React DOM `^19.3.1`, TypeScript `~7.0.2`, Vite `^8.4.0`, Tailwind CSS `^4.3.5`, Axios `^1.21.1`, react-pdf `^11.1.0`, pdfjs-dist `^6.5.438`, Radix UI, lucide-react |
| Backend/API | FastAPI `0.165.0`, Uvicorn `0.54.0`, Pydantic `2.14.4`, python-dotenv `1.2.4`, python-multipart `0.0.34`, httpx `0.29.0` |
| PDF/OCR | PyMuPDF `2.2`, pytesseract `0.3.13`, Pillow `13.0.0`, Tesseract system binary (local 5.4.0; Debian package in Docker) |
| AI/LLM | `google-genai` `3.6.1`; model configured via `GEMINI_MODEL`, default `gemini-3.5-flash-lite` |
| Testing | pytest `9.2.0`, Vitest `^5.1.2`, Testing Library, oxlint `^1.94.0` |
| Deployment | Render free Docker web service (`python:3.12-slim`), Vercel static Vite build, GitHub repository |

## F. Repository structure

Important source locations:

```text
invoice-extractor/
|-- AGENTS.md
|-- README.md
|-- Dockerfile
|-- render.yaml
|-- .env.example
|-- backend/
|   |-- requirements.txt
|   |-- app/
|   |   |-- main.py
|   |   |-- api/routes.py
|   |   |-- core/{config.py, errors.py, rate_limit.py}
|   |   |-- evaluation/gt_mapping.py
|   |   |-- schemas/{extraction.py, grounding.py, invoice.py}
|   |   `-- services/{gemini_prompt.py, gemini_service.py, identifier_service.py,
|   |                matching_service.py, ocr_service.py, pdf_service.py,
|   |                storage_service.py}
|   |-- scripts/{collect_dev_predictions.py, collect_heldout_predictions.py,
|   |            e2e_local.py, evaluate_grounding.py, evaluate_heldout.py,
|   |            verify_runtime.py}
|   `-- tests/
|-- frontend/
|   |-- package.json
|   |-- vercel.json
|   `-- src/{App.tsx, components/, services/, source-mapping/, types/, test/}
|-- test_data_v1.1/        # seen synthetic dataset
|-- unseen_data/           # user-provided unseen evaluation dataset (untracked)
`-- docs/
    |-- deployment.md
    |-- extraction_quality_backlog.md
    |-- final_validation_report.md
    |-- final_remediation_report.md
    `-- benchmark_and_validation_report.md
```

Generated folders such as `.venv/`, `node_modules/`, `dist/`, `.storage/`, `.eval/`, caches and build output are not part of the source tree.

## G. Local setup and execution

The following commands were verified on Windows from the project root.

1. **Prerequisites:** Python 3.12, Node.js with npm, Git, and Tesseract OCR. A local Tesseract installation used `C:\Program Files\Tesseract-OCR\tesseract.exe` with tessdata at `C:\Users\prasa\AppData\Local\Tesseract-OCR\tessdata`.

2. **Clone the repository:**

   ```powershell
   git clone https://github.com/Prasad7Paigude/invoice-extractor.git
   cd invoice-extractor
   ```

3. **Create and use a Python virtual environment:**

   ```powershell
   python -m venv backend\.venv
   backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```

   If a virtual environment already exists, reuse it rather than reinstalling unnecessarily.

4. **Configure Tesseract:** install Tesseract OCR with required language data. `TESSERACT_CMD` and `TESSDATA_DIR` may be set in `.env`; defaults in `backend/app/core/config.py` prefer a PATH binary and common Linux tessdata locations. Local Windows defaults point to the paths above.

5. **Configure the backend environment:** copy `.env.example` to `.env` and set `GEMINI_API_KEY` from Google AI Studio. Additional optional settings are read directly by backend configuration (`GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS`, `OCR_LANGUAGE`, `OCR_DPI`, `OCR_TIMEOUT_SECONDS`, `MAX_OCR_PAGES_PER_UPLOAD`, `MAX_CONCURRENT_OCR_UPLOADS`, `CORS_ALLOWED_ORIGINS`, `MAX_UPLOAD_MB`, `MAX_PAGES`). Never commit `.env` or expose the key to the frontend.

   The Gemini API key is required for semantic extraction. PDF upload, validation, native extraction and OCR do not call Gemini.

6. **Start the backend:**

   ```powershell
   backend\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend --host 127.0.0.1 --port 8000
   ```

   API docs: `http://localhost:8000/docs`.

7. **Install and start the frontend:**

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

   The browser URL is `http://localhost:5173`. Vite proxies `/api` to `http://127.0.0.1:8000`. For frontend environment options see `frontend/.env.example`; local development can use `VITE_API_BASE_URL=/api`. Production uses the Render API URL.

8. **Run tests:**

   ```powershell
   backend\.venv\Scripts\python.exe -m pytest backend\tests -q
   backend\.venv\Scripts\python.exe backend\scripts\e2e_local.py
   npm --prefix frontend run test
   npm --prefix frontend run lint
   npm --prefix frontend run build
   ```

   Automated unit tests mock Gemini and do not consume API quota. `e2e_local.py` also uses mocked Gemini predictions.

## H. API endpoints

Verified against the running OpenAPI schema. Upload and extraction are separate operations.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Liveness and application metadata |
| POST | `/api/invoices/upload` | Multipart `file`; optional `ocr_language`; validates and processes PDF without Gemini |
| GET | `/api/invoices/{document_id}/results` | Native/OCR processing result, extraction status, semantic extraction and grounding |
| GET | `/api/invoices/{document_id}/file` | Original uploaded PDF, byte-identical, for the current instance lifetime |
| POST | `/api/invoices/{document_id}/extract` | Explicit Gemini extraction plus automatic grounding; optional `model`; idempotent |

Unknown document IDs return structured 404 responses. Errors use `{"detail": "...", "error_code": "..."}`. Relevant public codes include `upload_busy` (503 with `Retry-After`), `ocr_workload_exceeded` (413), `rate_limit_exceeded` (429), `gemini_upstream_error` (502) and `gemini_rate_limit` (429).

## I. Dataset and testing guidance

- `test_data_v1.1/` is the seen synthetic dataset (9 PDFs) with ground-truth JSON files.
- `unseen_data/` is a held-out synthetic evaluation set (12 PDFs). Its invoices are structurally related variations of seen references, **not** an independent real-world distribution.
- No top-level `test_data/` directory exists in the current checkout; the seen dataset is `test_data_v1.1/`.
- `unseen_data/` is currently untracked in Git. Reviewers must obtain it separately from the project owner if it is absent from their checkout. Do not commit or publish it without approval.

Reviewers can use `unseen_data/` to explore the application, but should not treat results as evidence of real-world generalization. Detailed methodology and measured results are in [the benchmark and validation report](docs/benchmark_and_validation_report.md) and [the final validation report](docs/final_validation_report.md).

Ground-truth mapping is implemented in `backend/app/evaluation/gt_mapping.py` without altering original JSON files. Evaluator v2 reads raw ground-truth keys, maps line-item `cgst/sgst/igst/cess` to canonical `*_amount` names, flattens language-keyed `amount_in_words`, applies a conservative `reverse_charge` normalization, and keeps `taxable_value`/`tax_rate` as canonical names.

## J. Known issues and limitations

### Deployment and resource limitations

- Render free-tier instances can restart under repeated OCR-heavy workloads; a repeated scanned upload produced HTTP 502 and an instance restart during public verification. The exact cause was not conclusively established.
- Scanned and hybrid uploads can take approximately 40–60 seconds in the public deployment.
- OCR is limited to **four OCR-required pages per upload**. Larger OCR workloads return HTTP 413 with `ocr_workload_exceeded`. This is a resource limit, not reduced extraction quality; not every scanned invoice is supported on the free instance.
- One heavy upload is allowed at a time per backend process. Excess concurrent uploads receive HTTP 503 `upload_busy` with `Retry-After: 5`.
- The upload semaphore and rate limits are process-local and best-effort, not distributed protection.
- Free-tier cold starts and temporary, in-memory state can affect availability and persistence. Uploaded files do not survive restarts.

### AI and extraction limitations

- Gemini provider HTTP 503 errors can occur and are mapped to structured API errors.
- Extraction accuracy is model-dependent.
- Multilingual OCR, scanned text and complex layouts can produce incorrect or incomplete fields.
- Complete line-item row accuracy remains weaker than individual field-level accuracy.
- Grounding coverage is not equivalent to extraction accuracy; a matched box does not prove the semantic value is correct.
- Bounding-box validation is limited by available ground-truth annotations; scanned pages in the seen dataset have no box annotations.
- The synthetic evaluation datasets are insufficient to establish real-world generalization.
- `reverse_charge` normalization is conservative and can remain `None`.

See [the extraction quality backlog](docs/extraction_quality_backlog.md) for issue-by-issue status.

## K. Security and deployment notes

- The application is publicly accessible without authentication by design.
- `GEMINI_API_KEY` is stored only as a backend environment variable, never in frontend code, source or logs.
- CORS uses explicitly configured origins. CORS is not authentication and is not a security boundary.
- Uploads are constrained by file type/signature, 20 MB size and 30-page limits, with OCR workload and concurrency caps.
- Storage is temporary and in-memory/registry based; no database, persistent disk or paid service is used.
- Error responses are structured and do not expose keys, stack traces or filesystem paths.
- Full setup details are in [the deployment guide](docs/deployment.md).

## L. Project status

The application is suitable for a **supervised academic or technical demonstration** with the documented free-tier resource limitations. It is not production-ready and should not be represented as highly available or as having validated real-world accuracy.

The final benchmark was recorded before the reliability remediation. Prompts, model, schemas, extraction logic and grounding logic were not changed by that remediation, so no extraction accuracy was re-evaluated afterward. Reliability measurements are documented separately in [the final remediation report](docs/final_remediation_report.md).
