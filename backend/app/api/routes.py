"""REST endpoints for health, upload, results, and original-file retrieval."""

from __future__ import annotations

import logging

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.core.config import settings
from app.core.errors import APIError, DocumentNotFoundError, FileTooLargeError, InvalidPDFError
from app.core.rate_limit import ExtractionSlot, check_extract, check_upload, upload_slot
from app.schemas.invoice import ExtractionResponse, HealthResponse, UploadResponse
from app.services import gemini_service, matching_service
from app.services.pdf_service import process_pdf, validate_upload
from app.services.storage_service import store

router = APIRouter(prefix=settings.api_prefix, tags=["invoices"])
logger = logging.getLogger("invoice_extractor.grounding")


def _client_identity(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
    )


@router.post("/invoices/upload", response_model=UploadResponse)
async def upload_invoice(
    request: Request, file: UploadFile = File(...), ocr_language: str | None = None
) -> UploadResponse:
    """Validate and process an uploaded PDF using native text and OCR as needed."""
    check_upload(_client_identity(request))
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise InvalidPDFError("Only PDF files are accepted.")
    if file.size is not None and file.size > settings.max_upload_bytes:
        raise FileTooLargeError("The uploaded file is too large.")

    data = await file.read()
    validate_upload(data, filename)

    document = store.save_bytes(data, filename)
    try:
        # CPU-bound PDF/OCR work runs on a worker thread so /api/health stays
        # responsive. The process-local slot is non-blocking on the event loop.
        async with upload_slot():
            result = await run_in_threadpool(
                process_pdf,
                document.document_id,
                document.path,
                filename,
                ocr_language,
            )
    except APIError:
        store.remove(document.document_id)
        raise
    except Exception as exc:
        store.remove(document.document_id)
        raise APIError("The uploaded PDF could not be processed.") from exc

    store.set_result(document.document_id, result)
    return result


@router.post("/invoices/{document_id}/extract", response_model=ExtractionResponse)
async def extract_semantic(
    document_id: str, request: Request, model: str | None = None
) -> ExtractionResponse:
    """Run Gemini semantic extraction on an already-uploaded and processed PDF."""
    check_extract(_client_identity(request))
    document = store.get(document_id)
    if document.result is None:
        raise DocumentNotFoundError("No PDF processing result is available.")
    if document.semantic_extraction is not None:
        # Idempotent: repeated requests return the stored result without a new
        # inference call. Grounding is computed at most once per document.
        grounding = document.grounding
        if grounding is None and document.result is not None:
            grounding = await run_in_threadpool(
                matching_service.ground_extraction,
                document.semantic_extraction,
                document.result.pages,
            )
            store.set_grounding(document_id, grounding)
        return ExtractionResponse(
            document_id=document_id,
            status="completed",
            model=document.extraction_model or settings.gemini_model,
            extraction=document.semantic_extraction,
            grounding=grounding,
        )

    selected_model = model or settings.gemini_model
    try:
        with ExtractionSlot():
            extraction = await run_in_threadpool(
                gemini_service.extract_invoice,
                document.result.pages,
                document.result.filename,
                selected_model,
            )
    except APIError as exc:
        store.set_extraction_error(document_id, exc.message)
        raise
    except Exception:
        store.set_extraction_error(document_id, "Semantic extraction failed.")
        raise APIError("Semantic extraction failed.")

    if document.result is not None:
        try:
            grounding = await run_in_threadpool(
                matching_service.ground_extraction, extraction, document.result.pages
            )
        except Exception:
            logger.exception("Source grounding failed after successful extraction")
            grounding = None
    else:
        grounding = None

    store.set_semantic_result(document_id, extraction, selected_model, grounding)
    return ExtractionResponse(
        document_id=document_id,
        status="completed",
        model=selected_model,
        extraction=extraction,
        grounding=grounding,
    )


@router.get("/invoices/{document_id}/results", response_model=UploadResponse)
async def get_results(document_id: str) -> UploadResponse:
    """Return stored native processing results for a known document."""
    document = store.get(document_id)
    if document.result is None:
        raise DocumentNotFoundError(
            "No processing result is available for this document."
        )
    return document.result


@router.get("/invoices/{document_id}/file")
async def get_file(document_id: str) -> FileResponse:
    """Serve the original uploaded PDF using a generated, safe filename."""
    document = store.get(document_id)
    return FileResponse(
        path=document.path,
        media_type="application/pdf",
        filename=f"{document_id}.pdf",
    )
