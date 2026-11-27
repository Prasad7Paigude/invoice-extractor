"""PDF validation and unified native/OCR word extraction using PyMuPDF.

Coordinate convention
---------------------
Native: ``page.get_text("words")`` returns boxes in the *unrotated* PDF page
space, while ``page.rect`` describes the *visible* (rotated) page.
``page.rotation_matrix`` maps unrotated coordinates into visible space.

OCR: the page is rendered at ``OCR_DPI`` in its visible orientation, so OCR pixel
coordinates are normalized directly by the rendered image dimensions.

Both paths produce the same normalized [x1, y1, x2, y2] convention (top-left
origin, y down), relative to the visible page.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf

from app.core.config import settings
from app.core.errors import (
    APIError,
    EmptyPDFError,
    FileTooLargeError,
    InvalidPDFError,
    OCRWorkloadExceededError,
    PageLimitExceededError,
    PasswordProtectedPDFError,
)
from app.schemas.invoice import PageProcessingResult, UploadResponse, WordBox
from app.services.ocr_service import extract_words, validate_language

_PDF_SIGNATURE = b"%PDF-"


def validate_upload(data: bytes, filename: str) -> None:
    """Validate upload metadata and raw bytes before writing to storage."""
    if not filename.lower().endswith(".pdf"):
        raise InvalidPDFError("Only PDF files are accepted.")
    if len(data) > settings.max_upload_bytes:
        raise FileTooLargeError(
            f"The uploaded file exceeds the {settings.max_upload_mb} MB limit."
        )
    if not data:
        raise InvalidPDFError("The uploaded file is empty.")
    if not data[:1024].lstrip().startswith(_PDF_SIGNATURE):
        raise InvalidPDFError("The file does not have a valid PDF signature.")


def _normalized_word_boxes(
    page: pymupdf.Page, page_number: int, width: float, height: float
) -> list[WordBox]:
    """Convert native word boxes from unrotated PDF space into normalized visible space."""
    transform = page.rotation_matrix
    words: list[WordBox] = []
    for word_index, raw in enumerate(page.get_text("words")):
        x0, y0, x1, y1, text, block_no, line_no, word_no = raw[:8]
        corners = (
            pymupdf.Point(x0, y0),
            pymupdf.Point(x1, y0),
            pymupdf.Point(x0, y1),
            pymupdf.Point(x1, y1),
        )
        visible = [corner * transform for corner in corners]
        left = min(point.x for point in visible)
        top = min(point.y for point in visible)
        right = max(point.x for point in visible)
        bottom = max(point.y for point in visible)
        bbox = [
            round(min(1.0, max(0.0, left / width)), 6),
            round(min(1.0, max(0.0, top / height)), 6),
            round(min(1.0, max(0.0, right / width)), 6),
            round(min(1.0, max(0.0, bottom / height)), 6),
        ]
        if bbox[0] >= bbox[2] or bbox[1] >= bbox[3]:
            continue
        words.append(
            WordBox(
                text=str(text),
                bbox=bbox,
                page_number=page_number,
                word_index=word_index,
                source="native",
                confidence=None,
                block_number=int(block_no),
                line_number=int(line_no),
                word_number=int(word_no),
            )
        )
    return words


def _page_has_images(page: pymupdf.Page) -> bool:
    try:
        return bool(page.get_images(full=True))
    except Exception:
        return False


def _page_needs_ocr_raw(page: pymupdf.Page, text: str, word_count: int) -> bool:
    """Same conservative decision as _needs_ocr, using raw word counts."""
    if (
        word_count >= settings.native_text_min_words
        and len(text.strip()) >= settings.native_text_min_chars
    ):
        return False
    # A text-only page with a short label is still better handled natively;
    # OCR is justified when an image is present alongside weak native text.
    if not _page_has_images(page) and text.strip():
        return False
    return True


def _needs_ocr(page: pymupdf.Page, text: str, words: list[WordBox]) -> bool:
    """Decide OCR per page using configurable, conservative thresholds."""
    return _page_needs_ocr_raw(page, text, len(words))


def _average_confidence(words: list[WordBox]) -> float | None:
    values = [word.confidence for word in words if word.confidence is not None]
    if not values:
        return None
    return round(sum(values) / len(values), 4)


def process_pdf(
    document_id: str,
    path: Path,
    original_filename: str,
    ocr_language: str | None = None,
) -> UploadResponse:
    """Validate, then extract native text or OCR words from every page."""
    try:
        document = pymupdf.open(path)
    except Exception as exc:
        raise InvalidPDFError("The uploaded file could not be opened as a PDF.") from exc

    with document:
        if document.needs_pass or document.is_encrypted:
            raise PasswordProtectedPDFError(
                "Password-protected PDFs are not supported."
            )
        page_count = document.page_count
        if page_count == 0:
            raise EmptyPDFError("The PDF contains no pages.")
        if page_count > settings.max_pages:
            raise PageLimitExceededError(
                f"The PDF exceeds the {settings.max_pages} page limit."
            )

        # Preflight cheaply: identify pages that will require OCR before any
        # expensive rendering happens. Native-only 30-page PDFs remain allowed.
        ocr_page_count = 0
        for index in range(page_count):
            page = document[index]
            ocr_page_count += int(
                _page_needs_ocr_raw(
                    page, page.get_text("text") or "", len(page.get_text("words"))
                )
            )
        if ocr_page_count > settings.max_ocr_pages_per_upload:
            raise OCRWorkloadExceededError(
                f"This PDF needs {ocr_page_count} OCR pages; the limit is "
                f"{settings.max_ocr_pages_per_upload} per upload."
            )

        pages: list[PageProcessingResult] = []
        warnings: list[str] = []

        for index in range(page_count):
            page = document[index]
            page_number = index + 1
            try:
                rect = page.rect
                width, height = float(rect.width), float(rect.height)
                if width <= 0 or height <= 0:
                    raise ValueError("invalid page dimensions")

                native_text = page.get_text("text") or ""
                native_words = _normalized_word_boxes(page, page_number, width, height)

                if not native_text.strip() and not native_words and not _page_has_images(page):
                    pages.append(
                        PageProcessingResult(
                            page_number=page_number,
                            width=round(width, 3),
                            height=round(height, 3),
                            rotation=int(page.rotation),
                            text="",
                            extraction_method="none",
                            extraction_status="empty",
                            words=[],
                            word_count=0,
                        )
                    )
                    warnings.append(f"Page {page_number} is empty.")
                    continue

                if not _needs_ocr(page, native_text, native_words):
                    pages.append(
                        PageProcessingResult(
                            page_number=page_number,
                            width=round(width, 3),
                            height=round(height, 3),
                            rotation=int(page.rotation),
                            text=native_text,
                            extraction_method="native",
                            extraction_status="success",
                            words=native_words,
                            word_count=len(native_words),
                        )
                    )
                    continue

                requested_language = ocr_language or settings.ocr_language
                canonical_language = validate_language(requested_language)
                ocr_text, ocr_words = extract_words(page, page_number, canonical_language)
                pages.append(
                    PageProcessingResult(
                        page_number=page_number,
                        width=round(width, 3),
                        height=round(height, 3),
                        rotation=int(page.rotation),
                        text=ocr_text,
                        extraction_method="ocr",
                        extraction_status="success" if ocr_words else "no_native_text",
                        words=ocr_words,
                        word_count=len(ocr_words),
                        ocr_language=canonical_language,
                        ocr_dpi=settings.ocr_dpi,
                        ocr_confidence_avg=_average_confidence(ocr_words),
                    )
                )
                if not ocr_words:
                    warnings.append(
                        f"Page {page_number} produced no OCR words; it may be blank or unreadable."
                    )
            except Exception as exc:
                # Application errors must reach the caller with their structured
                # response; only unexpected page-level failures are contained.
                if isinstance(exc, APIError):
                    raise
                pages.append(
                    PageProcessingResult(
                        page_number=page_number,
                        width=1.0,
                        height=1.0,
                        rotation=0,
                        text="",
                        extraction_method="native",
                        extraction_status="failed",
                        words=[],
                    )
                )
                warnings.append(f"Page {page_number} could not be processed.")

        return UploadResponse(
            document_id=document_id,
            filename=original_filename,
            page_count=page_count,
            status="processed",
            pages=pages,
            warnings=warnings,
        )
