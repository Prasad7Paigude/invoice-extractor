"""Tesseract OCR for pages without sufficient native text.

Only word-level output (``pytesseract.image_to_data``) is used so that every OCR
word carries its own bounding box for later source grounding. Confidence values
are Tesseract's 0-100 scores rescaled to 0-1; they are not calibrated
probabilities. Invalid values (including -1) become ``None``.
"""

from __future__ import annotations

import gc
import re
import shutil
import subprocess
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image

from app.core.config import settings
from app.core.errors import (
    OCRConfigurationError,
    OCRProcessingError,
    OCRUnavailableError,
    PageRenderError,
)
from app.schemas.invoice import WordBox

_LANG_CODE = re.compile(r"^[A-Za-z_]+$")


def _tessdata_dir() -> str:
    """Tesseract accepts forward slashes on Windows; shlex would mangle backslashes."""
    return settings.tessdata_dir.replace("\\", "/")


def _ocr_config() -> str:
    # On Windows pytesseract splits with posix=False, which preserves quote
    # characters, so the (space-free) path must be passed unquoted.
    return f"--tessdata-dir {_tessdata_dir()} --oem 3 --psm 6"


def resolve_tesseract() -> str:
    """Locate the configured Tesseract binary and point pytesseract at it."""
    configured = settings.tesseract_cmd
    resolved = shutil.which(configured) or configured
    binary = Path(resolved)
    if not binary.is_file():
        raise OCRUnavailableError("The OCR engine is not available.")
    pytesseract.pytesseract.tesseract_cmd = str(binary)
    return str(binary)


def available_languages() -> list[str]:
    """List installed language codes using a safe argument list (no shell)."""
    binary = resolve_tesseract()
    try:
        result = subprocess.run(
            [binary, "--tessdata-dir", _tessdata_dir(), "--list-langs"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise OCRConfigurationError("OCR language data could not be read.") from exc
    if result.returncode not in (0, 1):
        raise OCRConfigurationError("OCR language data could not be read.")
    combined = (result.stdout or "") + (result.stderr or "")
    return [
        line.strip()
        for line in combined.splitlines()
        if _LANG_CODE.fullmatch(line.strip())
    ]


def validate_language(language: str | None = None) -> str:
    """Validate a ``+``-separated language configuration without silent fallback."""
    # Query strings decode '+' as a space, so accept either separator.
    requested = re.sub(r"\s+", "+", (language or settings.ocr_language).strip())
    if not requested:
        raise OCRConfigurationError("No OCR language is configured.")
    codes = requested.split("+")
    if any(not _LANG_CODE.fullmatch(code) for code in codes):
        raise OCRConfigurationError("The OCR language configuration is invalid.")

    missing = sorted(set(codes) - set(available_languages()))
    if missing:
        raise OCRConfigurationError(
            "Requested OCR language data is unavailable: " + ", ".join(missing)
        )
    return "+".join(codes)


def _as_int(value: object) -> int | None:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def _as_float(value: object) -> float | None:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def extract_words(
    page: pymupdf.Page, page_number: int, language: str | None = None
) -> tuple[str, list[WordBox]]:
    """Render one page, run OCR, and return text plus unified word objects."""
    langs = validate_language(language)
    resolve_tesseract()

    zoom = settings.ocr_dpi / 72.0
    try:
        pixmap = page.get_pixmap(
            matrix=pymupdf.Matrix(zoom, zoom),
            colorspace=pymupdf.csRGB,
            alpha=False,
        )
        rendered_width, rendered_height = pixmap.width, pixmap.height
        image = Image.frombytes("RGB", (rendered_width, rendered_height), pixmap.samples)
        del pixmap
    except Exception as exc:
        raise PageRenderError("The page could not be rendered for OCR.") from exc

    try:
        data = pytesseract.image_to_data(
            image,
            lang=langs,
            config=_ocr_config(),
            output_type=pytesseract.Output.DICT,
            timeout=settings.ocr_timeout_seconds,
        )
    except Exception as exc:
        text = str(exc).lower()
        if "timed out" in text or "timeout" in text:
            raise OCRProcessingError("OCR processing timed out.") from exc
        raise OCRProcessingError("OCR processing failed.") from exc
    finally:
        del image
        # Release the large rendered image deterministically on memory-limited hosts.
        gc.collect()

    candidates: list[
        tuple[tuple[int, int, int, int], str, list[float], float | None, int, int, int, int]
    ] = []
    for index, raw_text in enumerate(data.get("text", [])):
        token = str(raw_text).strip()
        if not token:
            continue
        left = _as_int(data["left"][index])
        top = _as_int(data["top"][index])
        box_width = _as_int(data["width"][index])
        box_height = _as_int(data["height"][index])
        if None in (left, top, box_width, box_height):
            continue
        assert left is not None and top is not None
        assert box_width is not None and box_height is not None
        if box_width <= 0 or box_height <= 0:
            continue

        confidence = None
        raw_confidence = _as_float(data["conf"][index])
        if raw_confidence is not None and 0.0 <= raw_confidence <= 100.0:
            confidence = round(raw_confidence / 100.0, 4)
        # Low-confidence words are still real source words. Keep them so Phase 4
        # can decide how to ground them; never fabricate or discard a confidence.
        # Invalid scores (e.g. -1) remain None per the unified schema.

        bbox = [
            left / rendered_width,
            top / rendered_height,
            (left + box_width) / rendered_width,
            (top + box_height) / rendered_height,
        ]
        bbox = [round(min(1.0, max(0.0, value)), 6) for value in bbox]
        if bbox[0] >= bbox[2] or bbox[1] >= bbox[3]:
            continue

        order = tuple(
            _as_int(data[key][index]) or 0  # type: ignore[arg-type]
            for key in ("block_num", "par_num", "line_num", "word_num")
        )
        candidates.append(
            (
                order,  # type: ignore[arg-type]
                token,
                bbox,
                confidence,
                order[0],
                order[1],
                order[2],
                order[3],
            )
        )

    # Tesseract's block/paragraph/line/word order is the closest available
    # approximation of reading order and is deterministic for a given image.
    candidates.sort(key=lambda item: item[0])

    words: list[WordBox] = []
    for word_index, item in enumerate(candidates):
        _, token, bbox, confidence, block_no, par_no, line_no, word_no = item
        words.append(
            WordBox(
                text=token,
                bbox=bbox,
                page_number=page_number,
                word_index=word_index,
                source="ocr",
                confidence=confidence,
                block_number=block_no,
                line_number=line_no,
                word_number=word_no,
            )
        )
    return " ".join(word.text for word in words), words
