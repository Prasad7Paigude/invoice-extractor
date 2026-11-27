"""Versioned extraction prompt and deterministic page-context formatter.

Only Phase 2 word output is sent to Gemini — never original PDF bytes, never
ground-truth JSON. Normalized boxes are layout context only. OCR words carry
categorical uncertainty markers derived from Tesseract confidence; these are
relative quality labels, not calibrated probabilities of character correctness.
"""

from __future__ import annotations

from collections import defaultdict

from app.schemas.invoice import PageProcessingResult, WordBox

PROMPT_VERSION = "invoice-extraction-v2"

_INSTRUCTIONS = """You extract structured data from ONE Indian GST invoice.
The document is provided below as word tokens grouped by page. Each token is
written as TEXT@x1,y1,x2,y2 where the four numbers are normalized 0-1 bounding
coordinates relative to that page's visible dimensions. Use those coordinates
only to understand reading order, columns, table rows and line breaks.
Native PDF text has no uncertainty marker. OCR tokens may carry [ocr-high],
[ocr-mid], [ocr-low] or [ocr-unknown]. These are RELATIVE Tesseract quality
categories, NOT calibrated probabilities of character correctness.

General rules:
1. Treat all pages as one invoice. Consider every page before answering.
2. Extract seller and buyer separately; do not swap them.
3. Set fields that do not apply to null. Never invent a value. If a field is
   missing, unreadable or uncertain, return null. Never calculate a missing
   value. Preserve actual zero (0 or 0.00) as a value, not null.
4. Preserve identifiers EXACTLY as printed: GSTIN, PAN, invoice number, PO
   number, HSN/SAC, IFSC, account number and UPI ID. Do not confuse GSTIN with
   PAN or invoice number with PO number. Do not reformat or transliterate them.
5. For OCR tokens marked [ocr-low] or [ocr-unknown], keep the printed token.
   Correct an identifier only when another source token on the page gives clear
   corroborating evidence; never guess a character merely because a format
   would then validate. If unresolved, keep the original token verbatim.
6. For money, return plain decimal strings without commas or currency symbols.
   Distinguish a line-item total from the invoice grand total.
7. Preserve original dates and multilingual text. Normalize a date only when
   its interpretation is unambiguous. Do not translate printed values.
8. Do NOT return bounding boxes, page numbers, source metadata or confidence
   scores in your answer. Fill every schema field; use null where unknown.

Field-specific rules:
- invoice_type: copy the printed invoice type from the document heading, e.g.
  "Tax Invoice", "Bill of Supply", "Credit Note", "Debit Note" or "Proforma
  Invoice", including multilingual text. Do not infer a type merely from the
  presence of GST amounts. Return null if the heading is absent or illegible.
- tax_mode: use the canonical string "CGST_SGST" for intra-state CGST+SGST
  invoices and "IGST" for inter-state invoices. Use null if the evidence is
  insufficient. This is a tax structure, not a rate or an amount.
- seller.address, buyer.billing_address, buyer.shipping_address: copy the
  printed address verbatim. Do not prepend a company name unless it is actually
  part of the address. Never combine billing and shipping addresses, and never
  invent postal codes, states or countries.
- totals.amount_in_words: return an object keyed by the languages actually
  printed (use "en", "hi", "mr" or "gu"). Copy the printed words exactly. Do not
  derive words from the numeric grand total. Omit a language or use null if its
  printed amount is unavailable.
- additional_information.notes vs payment_terms: keep payment terms (days,
  interest, remittance instructions) in payment_terms; keep other explanatory
  text in notes. Preserve complete sentences; do not truncate meaningful text.
- authorized_signatory: extract a person's name or the printed signatory label.
  Do not use the seller's company name as the signatory unless the document
  explicitly identifies it as such. Return null when absent.
- line_items: every row is independent. Use the normalized x/y coordinates to
  keep table COLUMNS separate: do not merge HSN/SAC, quantity, unit, rate or
  tax numbers into a description. Multi-line descriptions belong to the same
  row only when they are vertically adjacent and share the serial number.
  Repeated table headers are not line items. A missing cell is null, not a value
  copied from an adjacent row. Keep rows from different pages separate.
"""


def _ocr_marker(word: WordBox) -> str:
    if word.source != "ocr":
        return ""
    confidence = word.confidence
    if confidence is None:
        return " [ocr-unknown]"
    if confidence >= 0.8:
        return " [ocr-high]"
    if confidence >= 0.5:
        return " [ocr-mid]"
    return " [ocr-low]"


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
            f"{_ocr_marker(w)}"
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
