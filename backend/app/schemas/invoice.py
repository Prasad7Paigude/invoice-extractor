"""Pydantic contracts for unified word extraction, page results, and errors."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.extraction import InvoiceExtraction
from app.schemas.grounding import GroundingReport


class WordBox(BaseModel):
    """A single extracted word, regardless of whether it came from native text or OCR.

    ``confidence`` is only populated for OCR words, where it is Tesseract's
    0-100 score divided by 100. It is not a calibrated probability.
    """

    text: str
    bbox: list[float] = Field(..., min_length=4, max_length=4)
    page_number: int = Field(..., ge=1)
    word_index: int = Field(..., ge=0)
    source: Literal["native", "ocr"] = "native"
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    block_number: int | None = None
    line_number: int | None = None
    word_number: int | None = None

    @model_validator(mode="after")
    def _bbox_must_have_positive_area(self) -> "WordBox":
        x1, y1, x2, y2 = self.bbox
        if not (x1 < x2 and y1 < y2):
            raise ValueError("bbox must satisfy x1 < x2 and y1 < y2")
        return self


class PageProcessingResult(BaseModel):
    """Processing result for one page (1-based page number)."""

    page_number: int = Field(..., ge=1)
    width: float = Field(..., gt=0)
    height: float = Field(..., gt=0)
    rotation: int
    text: str
    extraction_method: Literal["native", "ocr", "none", "mixed"] = "native"
    extraction_status: Literal[
        "success", "no_native_text", "failed", "empty", "ocr_failed"
    ] = "success"
    words: list[WordBox] = Field(default_factory=list)
    word_count: int = Field(default=0, ge=0)
    ocr_language: str | None = None
    ocr_dpi: int | None = None
    ocr_confidence_avg: float | None = Field(default=None, ge=0.0, le=1.0)


class UploadResponse(BaseModel):
    """Response returned by upload and results endpoints."""

    document_id: str
    filename: str
    page_count: int = Field(..., ge=0)
    status: Literal["processed"]
    pages: list[PageProcessingResult]
    warnings: list[str] = Field(default_factory=list)
    extraction_status: Literal["not_requested", "completed", "failed"] = "not_requested"
    semantic_extraction: InvoiceExtraction | None = None
    grounding: GroundingReport | None = None
    extraction_error: str | None = None


class ExtractionResponse(BaseModel):
    """Response returned after an explicit Gemini extraction request."""

    document_id: str
    status: Literal["completed"]
    model: str
    extraction: InvoiceExtraction
    grounding: GroundingReport | None = None


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app: str
    version: str


class ErrorResponse(BaseModel):
    detail: str
    error_code: str
