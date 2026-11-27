"""Application error types and their HTTP mappings.

All client-facing messages are controlled and generic: no invoice contents,
filesystem paths, stack traces, or credentials are included.
"""

from __future__ import annotations


class APIError(Exception):
    """Base class for application errors with a stable HTTP contract."""

    status_code: int = 500
    error_code: str = "internal_error"

    def __init__(self, message: str, headers: dict[str, str] | None = None) -> None:
        self.message = message
        self.headers = headers or {}
        super().__init__(message)


class InvalidPDFError(APIError):
    status_code = 400
    error_code = "invalid_pdf"


class PasswordProtectedPDFError(APIError):
    status_code = 400
    error_code = "password_protected_pdf"


class EmptyPDFError(APIError):
    status_code = 400
    error_code = "empty_pdf"


class FileTooLargeError(APIError):
    status_code = 413
    error_code = "file_too_large"


class PageLimitExceededError(APIError):
    status_code = 413
    error_code = "page_limit_exceeded"


class DocumentNotFoundError(APIError):
    status_code = 404
    error_code = "document_not_found"


class StorageError(APIError):
    status_code = 500
    error_code = "storage_error"


class OCRConfigurationError(APIError):
    """Invalid client-supplied OCR configuration (e.g. an unknown language)."""

    status_code = 400
    error_code = "ocr_configuration_error"


class OCRUnavailableError(APIError):
    status_code = 503
    error_code = "ocr_unavailable"


class OCRProcessingError(APIError):
    status_code = 500
    error_code = "ocr_processing_error"


class PageRenderError(APIError):
    status_code = 500
    error_code = "page_render_error"


class GeminiConfigurationError(APIError):
    status_code = 500
    error_code = "gemini_configuration_error"


class GeminiRateLimitError(APIError):
    status_code = 429
    error_code = "gemini_rate_limit"


class GeminiTimeoutError(APIError):
    status_code = 504
    error_code = "gemini_timeout"


class GeminiUpstreamError(APIError):
    status_code = 502
    error_code = "gemini_upstream_error"


class InvalidModelOutputError(APIError):
    status_code = 422
    error_code = "gemini_invalid_output"


class RateLimitError(APIError):
    """Process-local, best-effort abuse protection (not distributed)."""

    status_code = 429
    error_code = "rate_limit_exceeded"


class OCRWorkloadExceededError(APIError):
    """Upload needs more OCR pages than the free-instance resource budget allows."""

    status_code = 413
    error_code = "ocr_workload_exceeded"


class UploadBusyError(APIError):
    """Another heavy PDF/OCR upload already holds the process-local slot."""

    status_code = 503
    error_code = "upload_busy"

    def __init__(self) -> None:
        super().__init__(
            "The service is busy processing another PDF. Please retry shortly.",
            headers={"Retry-After": "5"},
        )
