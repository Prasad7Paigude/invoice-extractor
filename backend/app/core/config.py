"""Centralized backend configuration.

Configuration is read from environment variables (with safe defaults) and from
the repository-level ``.env`` file. Secrets are never logged or exposed through
API responses. The Gemini API key is read only by the Gemini service and is
never logged or returned by an endpoint.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent

# .env lives at the project root. override=False keeps real environment
# variables authoritative when present.
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _env_int(name: str, default: int) -> int:
    """Read a positive integer from the environment, falling back safely."""
    try:
        value = int(os.environ.get(name, str(default)))
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


class Settings:
    """Mutable settings object; values are centralized and monkeypatchable in tests."""

    app_name: str = "Invoice Intelligence API"
    app_version: str = "3.0.0-phase3"
    api_prefix: str = "/api"

    # Gemini (free-tier Flash model; configurable, never hardcoded in callers).
    gemini_model: str = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    gemini_timeout_seconds: int = _env_int("GEMINI_TIMEOUT_SECONDS", 90)
    gemini_max_retries: int = _env_int("GEMINI_MAX_RETRIES", 2)

    # Upload limits.
    max_upload_mb: int = _env_int("MAX_UPLOAD_MB", 20)
    max_pages: int = _env_int("MAX_PAGES", 30)

    # OCR settings. Paths are backend-only and are never returned by the API.
    tesseract_cmd: str = os.environ.get(
        "TESSERACT_CMD", r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )
    tessdata_dir: str = os.environ.get(
        "TESSDATA_DIR", r"C:\Users\prasa\AppData\Local\Tesseract-OCR\tessdata"
    )
    ocr_language: str = os.environ.get("OCR_LANGUAGE", "eng")
    ocr_dpi: int = _env_int("OCR_DPI", 300)

    # Native-text sufficiency: below both thresholds, a page is a candidate for OCR.
    native_text_min_chars: int = _env_int("NATIVE_TEXT_MIN_CHARS", 12)
    native_text_min_words: int = _env_int("NATIVE_TEXT_MIN_WORDS", 3)

    # Controlled storage for uploaded PDFs (inside the project root).
    storage_dir: Path = BACKEND_DIR / ".storage" / "uploads"

    # Local frontend origins only.
    allowed_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()
