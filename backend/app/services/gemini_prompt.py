"""Versioned extraction prompt and deterministic page-context formatter.

Only Phase 2 word output is sent to Gemini — never original PDF bytes, never
ground-truth JSON. Normalized boxes are supplied purely as layout context; the
model is explicitly forbidden from returning coordinates or confidence scores.
"""

from __future__ import annotations

from collections import defaultdict

from app.schemas.invoice import PageProcessingResult

PROMPT_VERSION = "invoice-extraction-v1"

_INSTRUCTIONS = """You extract structured data from ONE Indian GST invoice.
The document is provided below as word tokens grouped by page. Each token is
written as TEXT@x1,y1,x2,y2 where the four numbers are normalized 0-1 bounding
coordinates relative to that page's visible dimensions. Use those coordinates
only to understand reading order, columns, table rows and line breaks.

Rules:
1. Treat all pages as one invoice. Consider every page before answering.
2. Extract seller and buyer separately; do not swap them.
3. Distinguish intra-state CGST + SGST from inter-state IGST. Set fields that do
   not apply to null.
4. Keep line items as separate rows; preserve serial numbers and associate each
   row with its own HSN/SAC, quantity, unit, rate, discount, taxable value, tax
   rate and tax amounts.
5. Preserve identifiers EXACTLY as printed: GSTIN, PAN, invoice number, PO number,
   HSN/SAC, IFSC, account number and UPI ID. Do not correct or reformat them.
6. Do not confuse invoice number with PO number, GSTIN with PAN, tax rate with
   amount, or a line-item total with the invoice grand total.
7. Preserve the original text of dates and amounts-in-words. Normalize a date
   only when its interpretation is unambiguous.
8. For money, return plain decimal strings without commas or currency symbols.
   Distinguish unknown values (null) from an actual zero (0 or 0.00).
9. If a field is missing, unreadable or uncertain, return null. NEVER invent a
   value, never calculate a missing value, and never create an extra line item.
10. For noisy OCR, correct obvious character noise only when surrounding
    evidence strongly supports the correction; otherwise keep the original text.
11. Do not translate business identifiers or multilingual text. You may map
    labels semantically, but keep printed values verbatim.
12. Do NOT return any bounding boxes, page numbers, source metadata or
    confidence scores in your answer. Fill every schema field; use null for
    unknown values.
"""


def _format_page(page: PageProcessingResult) -> str:
    header = (
        f"=== PAGE {page.page_number} | {page.width:.1f}x{page.height:.1f} pt | "
        f"rotation {page.rotation} | extraction {page.extraction_method} ==="
    )
    if not page.words:
        return header + "\n[no words extracted]"

    grouped: dict[tuple[int, int], list] = defaultdict(list)
    for word in sorted(
        page.words,
        key=lambda w: (w.block_number or 0, w.line_number or 0, w.word_index),
    ):
        grouped[(word.block_number or 0, word.line_number or 0)].append(word)

    lines = [header]
    for words in grouped.values():
        tokens = [
            f"{w.text}@{w.bbox[0]:.4f},{w.bbox[1]:.4f},{w.bbox[2]:.4f},{w.bbox[3]:.4f}"
            for w in sorted(words, key=lambda w: w.word_index)
        ]
        top = min(w.bbox[1] for w in words)
        lines.append(f"y={top:.4f} | " + " ".join(tokens))
    return "\n".join(lines)


def build_extraction_prompt(
    pages: list[PageProcessingResult], filename: str | None = None
) -> str:
    """Build the complete model input from Phase 2 page results."""
    parts = [f"PROMPT VERSION: {PROMPT_VERSION}", _INSTRUCTIONS]
    if filename:
        parts.append(f"Source filename: {filename}")
    parts.append(f"Number of pages: {len(pages)}")
    parts.extend(_format_page(page) for page in pages)
    return "\n\n".join(parts)
