"""Phase 6: OCR uncertainty signaling and conservative identifier handling."""

from __future__ import annotations

from app.schemas.extraction import InvoiceExtraction
from app.schemas.invoice import PageProcessingResult, WordBox
from app.services.gemini_prompt import PROMPT_VERSION, build_extraction_prompt
from app.services.identifier_service import correct_identifiers


def _word(text, confidence=None, source="ocr", x=0.1, y=0.1, index=0):
    return WordBox(
        text=text,
        bbox=[x, y, x + 0.1, y + 0.02],
        page_number=1,
        word_index=index,
        source=source,
        confidence=confidence,
    )


def _page(words):
    return PageProcessingResult(
        page_number=1, width=595, height=842, rotation=0, text="",
        words=words, word_count=len(words), extraction_method="ocr" if words and words[0].source == "ocr" else "native",
    )


def test_prompt_version_and_uncertainty_markers():
    pages = [_page([
        _word("INV", 0.95, index=0),
        _word("LOW", 0.2, index=1),
        _word("MID", 0.6, index=2),
        _word("UNKNOWN", None, index=3),
        _word("NATIVE", 0.9, source="native", index=4),
    ])]
    prompt = build_extraction_prompt(pages, "invoice.pdf")
    assert PROMPT_VERSION == "invoice-extraction-v2"
    assert "INV@0.1000,0.1000,0.2000,0.1200 [ocr-high]" in prompt
    assert "[ocr-low]" in prompt and "[ocr-mid]" in prompt and "[ocr-unknown]" in prompt
    assert "[ocr-" not in prompt.split("NATIVE@")[-1].split("\n")[0]
    assert "relative" in prompt.lower() and "not calibrated" in prompt.lower()


def test_prompt_has_field_specific_guidance():
    prompt = build_extraction_prompt([_page([_word("TAX", 0.9)])]).lower()
    for token in ("invoice_type", "cgst_sgst", "igst", "amount_in_words",
                  "payment_terms", "notes", "authorized_signatory",
                  "multi-line", "repeated table headers"):
        assert token in prompt


def test_high_confidence_ocr_token_is_preserved():
    extraction = InvoiceExtraction.model_validate(
        {"seller": {"gstin": "O7AAAFS0001A1Z5"}}
    )
    pages = [_page([_word("O7AAAFS0001A1Z5", 0.95)])]
    assert correct_identifiers(extraction, pages) == 0
    assert extraction.seller.gstin == "O7AAAFS0001A1Z5"


def test_low_confidence_identifier_corrected_from_native_evidence():
    extraction = InvoiceExtraction.model_validate(
        {"seller": {"gstin": "O7AAAFS0001A1Z5"}}
    )
    pages = [_page([
        _word("O7AAAFS0001A1Z5", 0.2, index=0),
        _word("07AAAFS0001A1Z5", 0.99, source="native", index=1),
    ])]
    assert correct_identifiers(extraction, pages) == 1
    assert extraction.seller.gstin == "07AAAFS0001A1Z5"


def test_low_confidence_identifier_without_evidence_is_preserved():
    extraction = InvoiceExtraction.model_validate(
        {"seller": {"gstin": "O7AAAFS0001A1Z5"}}
    )
    pages = [_page([_word("O7AAAFS0001A1Z5", 0.2)])]
    assert correct_identifiers(extraction, pages) == 0
    assert extraction.seller.gstin == "O7AAAFS0001A1Z5"


def test_missing_confidence_is_treated_as_unknown_not_corrected():
    extraction = InvoiceExtraction.model_validate(
        {"seller": {"gstin": "O7AAAFS0001A1Z5"}}
    )
    pages = [_page([
        _word("O7AAAFS0001A1Z5", None, index=0),
        _word("07AAAFS0001A1Z5", 0.99, source="native", index=1),
    ])]
    assert correct_identifiers(extraction, pages) == 0
    assert extraction.seller.gstin == "O7AAAFS0001A1Z5"


def test_native_text_alone_is_not_corrected():
    extraction = InvoiceExtraction.model_validate(
        {"seller": {"gstin": "O7AAAFS0001A1Z5"}}
    )
    pages = [_page([_word("O7AAAFS0001A1Z5", 0.99, source="native")])]
    assert correct_identifiers(extraction, pages) == 0
    assert extraction.seller.gstin == "O7AAAFS0001A1Z5"


def test_ambiguous_evidence_is_preserved():
    extraction = InvoiceExtraction.model_validate(
        {"seller": {"gstin": "O7AAAFS0001A1Z5"}}
    )
    pages = [_page([
        _word("O7AAAFS0001A1Z5", 0.2, index=0),
        _word("07AAAFS0001A1Z5", 0.99, source="native", index=1),
        _word("O7AAAFS000IA1Z5", 0.99, source="native", index=2),
        _word("O7AAAFS0001AIZ5", 0.99, source="native", index=3),
    ])]
    assert correct_identifiers(extraction, pages) == 0
    assert extraction.seller.gstin == "O7AAAFS0001A1Z5"


def test_format_valid_but_source_unverified_is_preserved():
    original = "27AAAFS0001A1Z5"
    extraction = InvoiceExtraction.model_validate(
        {"seller": {"gstin": original}}
    )
    pages = [_page([_word(original, 0.2)])]
    assert correct_identifiers(extraction, pages) == 0
    assert extraction.seller.gstin == original


def test_no_new_public_response_field_is_added():
    extraction = InvoiceExtraction.model_validate(
        {"seller": {"gstin": "O7AAAFS0001A1Z5"}}
    )
    before = set(extraction.model_dump())
    correct_identifiers(extraction, [_page([_word("O7AAAFS0001A1Z5", 0.2)])])
    assert set(extraction.model_dump()) == before
