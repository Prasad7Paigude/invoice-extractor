"""Gemini semantic extraction service.

Sends Phase 2 page words (not PDF bytes, not ground truth) to a free-tier Flash
model using structured output, then validates the response with Pydantic. The
API key is read from the environment only here and is never logged.
"""

from __future__ import annotations

import logging
import os
import time
from typing import Any

from google import genai

from app.core.config import settings
from app.core.errors import (
    GeminiConfigurationError,
    GeminiRateLimitError,
    GeminiTimeoutError,
    GeminiUpstreamError,
    InvalidModelOutputError,
)
from app.schemas.extraction import (
    InvoiceExtraction,
    InvoiceExtractionCore,
    normalize_reverse_charge,
)
from app.schemas.invoice import PageProcessingResult
from app.services.gemini_prompt import build_extraction_prompt
from app.services.identifier_service import correct_identifiers

logger = logging.getLogger("invoice_extractor.gemini")

_client: Any | None = None


def get_client() -> Any:
    """Create the SDK client once and reuse it for subsequent requests."""
    global _client
    if _client is None:
        _client = genai.Client()
    return _client


def _error_kind(exc: Exception) -> str:
    status = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    text = f"{type(exc).__name__} {exc}".lower()
    if status == 429 or "429" in text or "resource_exhausted" in text:
        return "rate_limit"
    if "quota" in text or "rate limit" in text:
        return "rate_limit"
    if status in (408, 504) or "timeout" in text or "timed out" in text or "deadline" in text:
        return "timeout"
    if status in (401, 403) or "api key" in text or "unauthenticated" in text:
        return "configuration"
    return "upstream"


def _raise_for_error(exc: Exception) -> None:
    kind = _error_kind(exc)
    if kind == "rate_limit":
        raise GeminiRateLimitError("The AI service is rate limiting requests.") from exc
    if kind == "timeout":
        raise GeminiTimeoutError("The AI service did not respond in time.") from exc
    if kind == "configuration":
        raise GeminiConfigurationError("The AI service configuration is invalid.") from exc
    raise GeminiUpstreamError("The AI service request failed.") from exc


def _request(
    prompt: str, model: str, schema: dict[str, Any]
) -> str:
    """Send one structured-output request with bounded retries."""
    attempts = max(1, settings.gemini_max_retries + 1)
    for attempt in range(attempts):
        try:
            interaction = get_client().interactions.create(
                model=model,
                input=prompt,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema,
                },
                timeout=float(settings.gemini_timeout_seconds),
            )
            text = getattr(interaction, "output_text", None)
            if not text:
                raise InvalidModelOutputError("The AI service returned an empty response.")
            return str(text)
        except InvalidModelOutputError:
            raise
        except Exception as exc:
            kind = _error_kind(exc)
            if kind == "configuration" or attempt == attempts - 1:
                _raise_for_error(exc)
            logger.warning(
                "Gemini request retryable failure (kind=%s, attempt=%d/%d, type=%s)",
                kind,
                attempt + 1,
                attempts,
                type(exc).__name__,
            )
            time.sleep(min(2**attempt, 4))
    raise GeminiUpstreamError("The AI service request failed.")


def extract_invoice(
    pages: list[PageProcessingResult],
    filename: str | None = None,
    model: str | None = None,
) -> InvoiceExtraction:
    """Extract a structured invoice from already-processed page words."""
    if not os.environ.get("GEMINI_API_KEY"):
        raise GeminiConfigurationError("No Gemini API key is configured.")
    selected_model = model or settings.gemini_model
    prompt = build_extraction_prompt(pages, filename)
    raw = _request(prompt, selected_model, InvoiceExtractionCore.model_json_schema())

    try:
        core = InvoiceExtractionCore.model_validate_json(raw)
    except Exception as exc:
        raise InvalidModelOutputError(
            "The AI response did not match the invoice schema."
        ) from exc

    extraction = InvoiceExtraction.model_validate(core.model_dump())
    extraction.reverse_charge_normalized = normalize_reverse_charge(
        extraction.invoice_metadata.reverse_charge
    )
    corrections = correct_identifiers(extraction, pages)
    logger.info(
        "Gemini extraction completed (model=%s, pages=%d, items=%d, identifier_corrections=%d)",
        selected_model,
        len(pages),
        len(extraction.line_items),
        corrections,
    )
    return extraction
