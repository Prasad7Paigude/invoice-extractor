# Deployment Guide

## Repository

- URL: https://github.com/Prasad7Paigude/invoice-extractor.git
- Default branch: `main`
- Visibility: **public** (preserved as existing repository setting)
- Baseline commit: `d1d1365b8a71a35aa69be34a2a5939a647ae9274`
- Latest pushed commit: see `git rev-parse origin/main` after pushing.

Push future changes from the project root:

```powershell
git status --short
git add <specific files>
git diff --cached
git commit -m "type(scope): imperative description"
git push origin main
```

All commits must follow Conventional Commits (`<type>(<scope>): <description>`).

## Architecture

Browser → Vercel (React/Vite) → Render (FastAPI) → Gemini API.

The backend exclusively owns the Gemini key, OCR, PDF parsing, extraction,
grounding, and temporary storage. The browser never contacts Gemini.

## Local development

Backend (Windows, project root):

```powershell
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --app-dir backend --host 127.0.0.1 --port 8000
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```

Frontend:

```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173, proxied to 127.0.0.1:8000 via Vite
npm run test
npm run lint
npm run build
```

Local frontend env (`frontend/.env`): `VITE_API_BASE_URL=/api` (optional; Vite proxy handles it).

## Render backend

Blueprint: `render.yaml` (root). Deployed service: `invoice-extractor-api`
(`srv-dc4q123l550s73a9mk2g`), Docker runtime, free plan, health check `/api/health`.
Live URL: `https://invoice-extractor-api-3i3f.onrender.com`.

Build: root `Dockerfile` (`python:3.12-slim`, `tesseract-ocr` + `tesseract-ocr-all`,
`pip install -r requirements.txt`, then `python verify_runtime.py`).
Start: `uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"`.

`backend/scripts/verify_runtime.py` fails the build if Tesseract, any of the 21
required languages (eng, hin, ben, tam, tel, mar, guj, urd, pan, kan, mal, deu,
fra, spa, ita, por, rus, ara, chi_sim, jpn, kor), or Python OCR/PDF/AI imports
are missing. Debian's Tesseract version may differ from local 5.4.0; this is
documented, not hidden.

### Manual Render steps

1. Sign in to Render and create a **Web Service** from
   `https://github.com/Prasad7Paigude/invoice-extractor.git` (or apply
   `render.yaml` via Blueprints). Use branch `main`, runtime **Docker**, plan **Free**.
2. Set environment variables in the Render dashboard (do **not** commit them):
   - `GEMINI_API_KEY` — from Google AI Studio; free tier only.
   - `CORS_ALLOWED_ORIGINS` — comma-separated, e.g.
     `http://localhost:5173,https://<your-vercel-app>.vercel.app`.
   - Optional: `GEMINI_MODEL=gemini-3.5-flash-lite`, `OCR_LANGUAGE=eng`,
     `MAX_UPLOAD_MB=20`, `MAX_PAGES=30`, `GEMINI_TIMEOUT_SECONDS=90`,
     `GEMINI_MAX_RETRIES=2`.
3. Health check path: `/api/health`.
4. Deploy and verify `GET /api/health` returns 200.

Render free-tier limits: 512 MB RAM, 750 instance-hours/month per workspace,
spin-down after ~15 minutes idle, cold start on first request (~1 minute).
Filesystem is ephemeral; uploaded PDFs and the in-memory registry do not survive
restarts or redeploys.

## Vercel frontend

- Root directory: `frontend`
- Framework preset: Vite
- Build command: `npm run build`
- Output directory: `dist`
- Install command: `npm install`
- Environment variable: `VITE_API_BASE_URL=https://<render-service>.onrender.com/api`
  (must include `/api`; must not contain secrets).

`frontend/vercel.json` records the build settings. No client-side router is used,
so refresh/direct navigation serves `index.html` normally. The existing project
`prasadpaigude/frontend` has Vite Root Directory `frontend`, SSO protection
disabled for public access, and its production URL is
`https://frontend-seven-theta-mzkz40z8gx.vercel.app`. Redeploy from the Vercel
dashboard after pushing changes or changing env vars; CLI deploys must run from
the repository root with `-p frontend` because the project root directory is
already set to `frontend`.

Deployment protection must remain off for public reviewer access.

## Public access safeguards (verified)

- Upload limit 20 MB / 30 pages; invalid, corrupt, encrypted and zero-page PDFs rejected.
- Content signature is checked, not just filename/MIME.
- Process-local, best-effort per-IP rate limits: upload 120/min, extract 60/min;
  extraction concurrency capped at 2. Returns structured 429 `rate_limit_exceeded`.
  This is **not** distributed or enterprise-grade protection.
- CORS uses explicit configured origins; no wildcard with credentials.
- Errors return safe messages only; no stack traces, paths, or credentials.
- Invoice IDs are 32-character random hex; file download only for registered IDs.
- Uploaded filenames never become filesystem paths.
- Temporary storage is capped at 50 documents and stale files are removed on startup.
- PDF/OCR work runs in a worker thread; `/api/health` stays responsive during uploads.
- One heavy PDF/OCR upload per process (`MAX_CONCURRENT_OCR_UPLOADS=1`); excess requests get structured 503 `upload_busy` and `Retry-After: 5`.
- Tesseract subprocess timeout `OCR_TIMEOUT_SECONDS=120`; timeouts are structured `ocr_processing_error` failures, never partial successes.
- Preflight OCR cap `MAX_OCR_PAGES_PER_UPLOAD=4`; heavier uploads get structured 413 `ocr_workload_exceeded`. Native-only 30-page PDFs remain allowed.
- `OMP_THREAD_LIMIT=1` bounds Tesseract threading; OCR DPI/languages unchanged.

## Known limitations

- Invoices are stored only for the lifetime of the Render instance.
- First request after spin-down may be slow; the UI states this.
- Gemini free-tier quotas and availability are not guaranteed; provider 503s may still surface as structured 502 responses.
- Scanned PDFs needing more than 4 OCR pages are rejected on the free instance. This is a resource trade-off, not an extraction-quality change.
- Public endpoints are best-effort protected, not authenticated.
- Extraction is not universally accurate; see `docs/extraction_quality_backlog.md`.
- No authentication, database, persistent disk, or paid service is used.

## Verification commands

```powershell
# Backend
backend\.venv\Scripts\python.exe -m pytest backend\tests -q
backend\.venv\Scripts\python.exe backend\scripts\e2e_local.py

# Frontend
npm --prefix frontend run test
npm --prefix frontend run lint
npm --prefix frontend run build

# Container runtime check (inside image)
python verify_runtime.py
```

## Verified live smoke tests

- Render `/api/health` returned HTTP 200 with the expected JSON.
- CORS response allowed the Vercel production origin explicitly.
- Live upload → extract → results → file workflow on INV-01 returned 200 at every
  step, with 4 line items, grounding present and byte-identical PDF retrieval.
- The Vercel production bundle contains the Render API base URL.
- Browser test: public page loaded, uploaded INV-01, ran Gemini extraction,
  rendered the extraction panel with grounding statuses, and clicking a matched
  field produced a visible PDF bounding box; browser console errors: 0.

These verification steps consumed one live Gemini inference on a development
document. No held-out invoice was used for tuning.
