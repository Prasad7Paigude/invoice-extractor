"""Deterministic field-to-source matching for extracted invoice values.

The engine never changes a semantic value and never invents coordinates. It
searches only the words produced in Phase 2 (native or OCR), builds bounding
boxes from the actual matched words, and marks weak evidence as ``ambiguous``
or ``unmatched``. No Gemini call and no PDF re-extraction happens here.
"""

from __future__ import annotations

import re
import string
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable

from app.schemas.extraction import InvoiceExtraction
from app.schemas.grounding import (
    FieldGrounding,
    GroundingReport,
    GroundingSummary,
)
from app.schemas.invoice import PageProcessingResult, WordBox

IDENTIFIER_FIELDS = {
    "gstin", "pan", "invoice_number", "po_number", "hsn_sac", "ifsc",
    "account_number", "upi_id",
}
NUMERIC_FIELDS = {
    "rate", "discount", "taxable_value", "tax_rate", "cgst_rate", "cgst_amount",
    "sgst_rate", "sgst_amount", "igst_rate", "igst_amount", "cess_rate",
    "cess_amount", "total_amount", "cgst_total", "sgst_total", "igst_total",
    "cess_total", "total_tax", "subtotal", "total_taxable_value",
    "other_charges", "pre_rounding_total", "round_off", "grand_total",
    "quantity", "sr_no",
}
LABEL_HINTS: dict[str, tuple[str, ...]] = {
    "gstin": ("gstin", "gst no"),
    "pan": ("pan",),
    "invoice_number": ("invoice no", "bill no", "invoice number"),
    "invoice_date": ("invoice date", "date"),
    "due_date": ("due date",),
    "po_number": ("po no", "purchase order"),
    "name": ("seller", "buyer"),
    "address": ("address", "seller", "buyer"),
    "grand_total": ("grand total", "total"),
    "subtotal": ("subtotal", "sub total"),
    "taxable_value": ("taxable",),
    "cgst_amount": ("cgst",),
    "sgst_amount": ("sgst",),
    "igst_amount": ("igst",),
    "total_tax": ("total tax",),
    "round_off": ("round off", "round-off"),
    "ifsc": ("ifsc",),
    "account_number": ("account no", "a/c no"),
    "reverse_charge": ("reverse charge",),
}
MAX_SEQUENCE_TOKENS = 12
ROW_Y_TOLERANCE = 0.02
_SCORE_TOLERANCE = 0.01
_PUNCT = string.punctuation + "₹।|"


@dataclass(frozen=True)
class IndexedWord:
    page: int
    text: str
    bbox: tuple[float, float, float, float]
    block: int
    line: int
    index: int
    source: str


@dataclass(frozen=True)
class Candidate:
    page: int
    words: tuple[IndexedWord, ...]
    score: float
    method: str


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKC", str(text)).casefold().strip()


def _relaxed_token(text: str) -> str:
    return _fold(text).strip(_PUNCT)


def _parse_number(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    text = unicodedata.normalize("NFKC", str(value)).strip()
    text = text.replace(",", "").replace("₹", "").replace("%", "")
    text = re.sub(r"(?i)\b(?:inr|rs\.?)\b", "", text).strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except (InvalidOperation, ValueError):
        return None


def _index_pages(pages: list[PageProcessingResult]) -> dict[int, list[IndexedWord]]:
    index: dict[int, list[IndexedWord]] = {}
    for page in pages:
        words = [
            IndexedWord(
                page=page.page_number,
                text=w.text,
                bbox=tuple(w.bbox),  # type: ignore[arg-type]
                block=w.block_number or 0,
                line=w.line_number or 0,
                index=w.word_index,
                source=w.source,
            )
            for w in page.words
        ]
        words.sort(key=lambda w: (w.block, w.line, w.index))
        index[page.page_number] = words
    return index


def _context_bonus(
    words: list[IndexedWord], start: int, end: int, field_name: str, path: str
) -> float:
    nearby = words[max(0, start - 6) : start] + words[end + 1 : end + 4]
    text = " ".join(_fold(w.text) for w in nearby)
    bonus = 0.0
    hints = LABEL_HINTS.get(field_name, ())
    if hints and any(hint in text for hint in hints):
        bonus += 0.15
    if path.startswith("seller.") and "seller" in text:
        bonus += 0.10
    if path.startswith("buyer.") and "buyer" in text:
        bonus += 0.10
    return bonus


def _candidate_from_words(
    page: int, words: list[IndexedWord], start: int, length: int,
    score: float, method: str, path: str
) -> Candidate:
    chosen = words[start : start + length]
    return Candidate(
        page=page,
        words=tuple(chosen),
        score=score + _context_bonus(words, start, start + length - 1,
                                     path.rsplit(".", 1)[-1], path),
        method=method,
    )


def _find_candidates(
    path: str, value: str, index: dict[int, list[IndexedWord]]
) -> list[Candidate]:
    field_name = path.rsplit(".", 1)[-1]
    candidates: list[Candidate] = []

    if field_name in IDENTIFIER_FIELDS:
        target = _fold(value)
        for page, words in index.items():
            for position, word in enumerate(words):
                if _fold(word.text) == target:
                    candidates.append(
                        _candidate_from_words(
                            page, words, position, 1, 1.0, "exact_identifier", path
                        )
                    )
        return candidates

    if field_name in NUMERIC_FIELDS:
        target_number = _parse_number(value)
        if target_number is None:
            return []
        for page, words in index.items():
            for position, word in enumerate(words):
                if _parse_number(word.text) == target_number:
                    candidates.append(
                        _candidate_from_words(
                            page, words, position, 1, 0.95, "numeric", path
                        )
                    )
        return candidates

    tokens = [_relaxed_token(token) for token in value.split()]
    tokens = [token for token in tokens if token]
    if not tokens or len(tokens) > MAX_SEQUENCE_TOKENS:
        return []
    if len(tokens) == 1 and len(tokens[0]) < 4:
        return []

    for page, words in index.items():
        relaxed = [_relaxed_token(word.text) for word in words]
        for start in range(len(words) - len(tokens) + 1):
            if relaxed[start : start + len(tokens)] == tokens:
                candidates.append(
                    _candidate_from_words(
                        page, words, start, len(tokens), 0.9, "multiword", path
                    )
                )
    return candidates


def _combined_bbox(words: Iterable[IndexedWord]) -> list[float]:
    boxes = [word.bbox for word in words]
    left = min(box[0] for box in boxes)
    top = min(box[1] for box in boxes)
    right = max(box[2] for box in boxes)
    bottom = max(box[3] for box in boxes)
    clamped = [
        round(min(1.0, max(0.0, value)), 6)
        for value in (left, top, right, bottom)
    ]
    if clamped[0] >= clamped[2]:
        clamped[2] = min(1.0, clamped[0] + 0.0001)
    if clamped[1] >= clamped[3]:
        clamped[3] = min(1.0, clamped[1] + 0.0001)
    return clamped


def _select(
    path: str, value: Any, index: dict[int, list[IndexedWord]],
    pool: dict[int, list[IndexedWord]] | None = None
) -> FieldGrounding:
    if value is None or (isinstance(value, str) and not value.strip()):
        return FieldGrounding(value=None, status="not_found")
    text_value = str(value)
    search_index = pool if pool is not None else index
    candidates = _find_candidates(path, text_value, search_index)
    if not candidates:
        return FieldGrounding(value=text_value, status="unmatched", method=None)
    best = max(candidate.score for candidate in candidates)
    top = [c for c in candidates if abs(c.score - best) <= _SCORE_TOLERANCE]
    if len(top) > 1:
        return FieldGrounding(
            value=text_value,
            status="ambiguous",
            method=top[0].method,
            candidates=len(top),
        )
    winner = top[0]
    return FieldGrounding(
        value=text_value,
        page=winner.page,
        bbox=_combined_bbox(winner.words),
        status="matched",
        method=winner.method,
        matched_text=" ".join(word.text for word in winner.words),
        candidates=1,
    )


def _ground_value(
    path: str, value: Any, index: dict[int, list[IndexedWord]],
    pool: dict[int, list[IndexedWord]] | None = None
) -> dict[str, FieldGrounding]:
    if isinstance(value, dict):
        return {
            f"{path}.{key}": _select(f"{path}.{key}", item, index, pool)
            for key, item in value.items()
        }
    return {path: _select(path, value, index, pool)}


def _row_pool(
    item: Any, index: dict[int, list[IndexedWord]]
) -> dict[int, list[IndexedWord]] | None:
    """Restrict a line item's field search to the matched description row."""
    for field in ("description", "hsn_sac"):
        value = getattr(item, field, None)
        if not value:
            continue
        candidates = _find_candidates(f"line_items.{field}", str(value), index)
        if len(candidates) != 1:
            continue
        winner = candidates[0]
        tops = [word.bbox[1] for word in winner.words]
        bottoms = [word.bbox[3] for word in winner.words]
        low, high = min(tops) - ROW_Y_TOLERANCE, max(bottoms) + ROW_Y_TOLERANCE
        if high - low > 0.1:
            continue
        return {
            winner.page: [
                word for word in index[winner.page] if low <= word.bbox[1] <= high
            ]
        }
    return None


def ground_extraction(
    extraction: InvoiceExtraction, pages: list[PageProcessingResult]
) -> GroundingReport:
    """Ground every semantic field against Phase 2 words."""
    index = _index_pages(pages)
    fields: dict[str, FieldGrounding] = {}
    data = extraction.model_dump(exclude={"reverse_charge_normalized", "line_items"})
    for section, values in data.items():
        if not isinstance(values, dict):
            continue
        for key, value in values.items():
            fields.update(_ground_value(f"{section}.{key}", value, index))

    for position, item in enumerate(extraction.line_items):
        row_key = str(item.sr_no) if item.sr_no is not None else str(position + 1)
        pool = _row_pool(item, index)
        for key, value in item.model_dump().items():
            fields.update(
                _ground_value(f"line_items.{row_key}.{key}", value, index, pool)
            )

    summary = GroundingSummary(total=len(fields))
    for grounding in fields.values():
        setattr(summary, grounding.status, getattr(summary, grounding.status) + 1)
    return GroundingReport(fields=fields, summary=summary)
