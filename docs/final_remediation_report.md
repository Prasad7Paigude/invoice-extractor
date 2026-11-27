# Final Engineering Remediation Report

Commit: `1ffd9d3d1eaa8b8e72e8d6cb0fca02c767335c93`
(`fix(api): prevent OCR workloads from blocking health checks`)

## 1. Root cause confirmed

The upload route was `async def` but called synchronous PyMuPDF/Tesseract work directly on the event loop. Local reproduction before the fix showed health latency up to 4.755 s for a 2-page scanned PDF, close to Render's 5 s health-check timeout. Gemini inference was likewise invoked synchronously from an async route. Upload concurrency was only rate-limited per IP, not bounded by resource usage, and Tesseract had no explicit timeout.

## 2. Files modified

- `backend/app/api/routes.py` — thread offload for upload, Gemini and grounding; async upload slot.
- `backend/app/services/pdf_service.py` — preflight OCR page count and workload cap.
- `backend/app/services/ocr_service.py` — Tesseract timeout, structured timeout error, deterministic image cleanup.
- `backend/app/core/config.py` — OCR timeout, OCR page cap, upload concurrency settings.
- `backend/app/core/rate_limit.py` — async upload semaphore with non-blocking rejection.
- `backend/app/core/errors.py` — new `OCRWorkloadExceededError`, `UploadBusyError` with `Retry-After`.
- `backend/app/main.py` — propagate structured error headers.
- `backend/tests/test_reliability.py` — 5 new reliability tests.
- `Dockerfile` — `OMP_THREAD_LIMIT=1`.
- `render.yaml` — new environment variables.
- Documentation updated in `README.md`, `docs/deployment.md`, `docs/extraction_quality_backlog.md`.

No prompt, model, schema, extraction logic, grounding algorithm, frontend or benchmark artifact was changed.

## 3. Architectural changes

Synchronous heavy work now executes through `starlette.concurrency.run_in_threadpool`, keeping the single Uvicorn loop available for health and lightweight requests. Heavy uploads reserve a process-local `anyio.Semaphore` without blocking the loop; excess requests get structured 503 with `Retry-After: 5`. Gemini inference and source grounding are also offloaded, preserving idempotency and existing error mapping.

## 4. Concurrency strategy

`MAX_CONCURRENT_OCR_UPLOADS=1` per process. This is best-effort and process-local, not distributed protection. Existing per-IP rate limits remain. Slots are released on success, failure and timeout via context managers.

## 5. OCR timeout behavior

`OCR_TIMEOUT_SECONDS=120` is passed to `pytesseract.image_to_data`. Timeout exceptions become `OCRProcessingError` with message `OCR processing timed out.`; no partial successful result is returned. The rendered PIL image is deleted and `gc.collect()` runs in `finally`.

## 6. Resource policy

Preflight counts pages needing OCR before rendering. `MAX_OCR_PAGES_PER_UPLOAD=4` rejects heavier uploads with HTTP 413 `ocr_workload_exceeded` and cleans up stored files. A 30-page digital PDF remains valid; a 30-page scanned PDF is rejected. `OMP_THREAD_LIMIT=1` bounds Tesseract threading. OCR DPI (300) and all 21 languages are unchanged.

## 7. Backend test results

`pytest backend/tests -q`: **110 passed, 0 failed** (105 existing + 5 new). New tests cover event-loop responsiveness, bounded concurrency, slot release on success/failure, OCR workload cap with cleanup, and OCR timeout mapping.

## 8. Frontend test results

Frontend: 4 test files / **16 tests passed**; `oxlint` completed with 2 pre-existing warnings; `npm run build` succeeded with a pre-existing chunk-size warning. Frontend code unchanged. `api.ts` already surfaces backend `detail` messages, so 413/429/503/timeout errors display meaningfully without changes.

## 9. Event-loop responsiveness measurements

Controlled test: 3 concurrent health requests during a blocked upload all returned 200 in under 1 s.
Real local scanned upload: 27 health samples, max latency **0.016 s**, mean 0.0017 s.
Public idle health: 0.25–0.406 s (3 samples).
Public health during a repeated scanned upload: max latency 1.485 s, no sample over 5 s; several samples returned 502 while the instance restarted (see §13).

## 10. Memory measurements

Local peak RSS sampled during OCR: **172.2 MB** for 2 scanned pages, **203.4 MB** for 4 scanned pages. The 4-page cap leaves meaningful headroom under the ~512 MB Render free-tier budget. A 30-page scanned PDF was not claimed safe locally or on Render.

## 11. Local integration results

`backend/scripts/e2e_local.py`: all 9 seen invoices passed upload → processing → extraction (mocked) → results → byte-identical file retrieval; invalid PDF rejected.

## 12. Render deployment status

Push to `main` triggered deploys `dep-dc4sa55bedkc73e25fgg` (new_commit) and `dep-dc4sa5ko3iic73cvjfqg` (blueprint_sync); both reached **live**. No new Render service or paid plan was created.

## 13. Public smoke-test results

| Test | Result |
|---|---|
| `/api/health` | 200, 0.25–0.406 s |
| `/docs` | 200 |
| Digital upload | 200, 0.5 s |
| Digital extraction | 200, 4 items, grounding present |
| Digital file retrieval | 200, byte-identical |
| Scanned upload (2 pages) | 200, 59.84 s |
| Hybrid upload (5 pages, 2 OCR) | 200, 41.59 s |
| 5-page scanned upload | 413 `ocr_workload_exceeded` |
| Concurrent scanned uploads | first 200, second 503 `upload_busy` with `Retry-After` |
| Repeated scanned upload with health polling | **502 after 47.6 s; Render instance restarted at 18:16:16** |
| Vercel UI after deploy | 200, 0 console errors |

Render logs showed no explicit OOM text, but the restart during the second scanned upload indicates remaining free-tier resource fragility. Gemini 503s observed earlier are provider-side and distinct from application failures.

## 14. Remaining limitations

- Repeated OCR-heavy uploads can still trigger a Render free-tier instance restart; the exact cause is not proven from logs (likely memory pressure).
- Scanned/hybrid uploads take 40–60 s publicly.
- OCR workload capped at 4 pages; not all scanned invoices are supported on the free instance.
- Rate/concurrency controls are process-local, not distributed.
- Gemini provider 503s remain outside application control.
- Ephemeral storage and cold starts remain.

## 15. Final acceptance decision

**PASS WITH LIMITATIONS.** The original event-loop blocking, unbounded heavy concurrency, missing OCR timeout and unstated resource policy are fixed and verified locally and publicly. One residual operational risk remains: a repeated scanned upload caused a Render restart and HTTP 502. Digital and single scanned/hybrid workflows work publicly. The application is demonstrable but not fully stable for unattended repeated OCR-heavy public use on the free tier.
