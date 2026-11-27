"""Conservative, evidence-based handling of low-confidence OCR identifiers.

The service never invents a corrected character. A change is made only when a
format-valid variant of the original OCR token is found verbatim in an
independent source token (native PDF text or a high-confidence OCR word).
Otherwise the original token is preserved and a safe warning is logged.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass
from typing import Iterator

from app.schemas.extraction import InvoiceExtraction
from app.schemas.invoice import PageProcessingResult

logger = logging.getLogger("invoice_extractor.identifiers")

LOW_CONFIDENCE = 0.5
HIGH_CONFIDENCE = 0.8
_GSTIN = re.compile(r"^[0-9A-Z]{15}$")
_PAN = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")
_IFSC = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
_HSN = re.compile(r"^\d{4,8}$")
_CONFUSIONS = {"O": "0", "0": "O", "I": "1", "1": "I",
               "S": "5", "5": "S", "B": "8", "8": "B"}
_VALIDATORS = {
    "gstin": _GSTIN, "pan": _PAN, "ifsc": _IFSC, "hsn_sac": _HSN,
}


@dataclass(frozen=True)
class SourceToken:
    text: str
    page: int
    source: str
    confidence: float | None


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKC", str(text)).strip()


def _is_valid(kind: str, text: str) -> bool:
    pattern = _VALIDATORS.get(kind)
    return bool(pattern and pattern.fullmatch(_fold(text).upper()))


def _identifier_targets(extraction: InvoiceExtraction) -> Iterator[tuple[object, str, str]]:
    for section in ("invoice_metadata", "seller", "buyer", "additional_information"):
        obj = getattr(extraction, section)
        for field in ("gstin", "pan", "ifsc", "invoice_number", "po_number",
                      "account_number", "upi_id"):
            if hasattr(obj, field):
                yield obj, field, field
    for item in extraction.line_items:
        yield item, "hsn_sac", "hsn_sac"


def _source_tokens(pages: list[PageProcessingResult]) -> list[SourceToken]:
    tokens: list[SourceToken] = []
    for page in pages:
        for word in page.words:
            tokens.append(
                SourceToken(word.text, page.page_number, word.source, word.confidence)
            )
    return tokens


def _variants(text: str, kind: str) -> list[str]:
    """Generate deterministic single-character confusion variants."""
    base = _fold(text).upper()
    found: set[str] = set()
    for index, char in enumerate(base):
        replacement = _CONFUSIONS.get(char)
        if not replacement:
            continue
        candidate = base[:index] + replacement + base[index + 1 :]
        if _is_valid(kind, candidate):
            found.add(candidate)
    return sorted(found)


def correct_identifiers(
    extraction: InvoiceExtraction, pages: list[PageProcessingResult]
) -> int:
    """Return the number of identifiers corrected from independent evidence."""
    tokens = _source_tokens(pages)
    corrected = 0
    for obj, field, kind in _identifier_targets(extraction):
        value = getattr(obj, field)
        if not value:
            continue
        folded = _fold(value)
        low_conf_tokens = [
            token for token in tokens
            if token.source == "ocr"
            and token.confidence is not None
            and token.confidence < LOW_CONFIDENCE
            and _fold(token.text) == folded
        ]
        if not low_conf_tokens:
            continue

        # Format validity alone is never evidence of correctness. Even a
        # syntactically valid token may be corrected, but only when an
        # independent source token establishes the alternative.
        independent = {
            _fold(token.text).upper()
            for token in tokens
            if token.source == "native"
            or (token.confidence is not None and token.confidence >= HIGH_CONFIDENCE)
        }
        candidates = [
            variant for variant in _variants(folded, kind) if variant in independent
        ]
        unique = sorted(set(candidates))
        if len(unique) == 1:
            setattr(obj, field, unique[0])
            corrected += 1
            logger.warning("Identifier corrected from independent evidence (%s)", field)
        else:
            logger.warning("Low-confidence identifier preserved (%s)", field)
    return corrected
