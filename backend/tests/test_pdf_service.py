"""Native extraction, word metadata, and coordinate verification."""

from __future__ import annotations

import pytest

from app.services.pdf_service import process_pdf
from tests.fixtures.generate_fixtures import (
    MARKER_ORIGIN,
    MARKER_TEXT,
    build_five_page_invoice,
    build_no_text_pdf,
    build_rotated_pdf,
)

DUMMY_ID = "a" * 32


def test_five_page_document_structure(tmp_path):
    pdf = build_five_page_invoice(tmp_path / "invoice.pdf")
    result = process_pdf(DUMMY_ID, pdf, pdf.name)

    assert result.document_id == DUMMY_ID
    assert result.page_count == 5
    assert [page.page_number for page in result.pages] == [1, 2, 3, 4, 5]
    assert all(page.width > 0 and page.height > 0 for page in result.pages)
    assert all(page.rotation in (0, 90, 180, 270) for page in result.pages)
    assert all(page.text.strip() for page in result.pages)
    assert all(page.extraction_method == "native" for page in result.pages)
    assert all(page.extraction_status == "success" for page in result.pages)


def test_word_bounding_boxes_are_normalized(tmp_path):
    pdf = build_five_page_invoice(tmp_path / "invoice.pdf")
    result = process_pdf(DUMMY_ID, pdf, pdf.name)

    word_count = 0
    for page in result.pages:
        assert page.words
        for word in page.words:
            word_count += 1
            assert len(word.bbox) == 4
            assert all(isinstance(value, (int, float)) for value in word.bbox)
            assert all(0.0 <= value <= 1.0 for value in word.bbox)
            assert word.bbox[0] <= word.bbox[2]
            assert word.bbox[1] <= word.bbox[3]
            assert word.block_number is not None
            assert word.line_number is not None
            assert word.word_number is not None
    assert word_count > 100


def test_words_are_associated_with_correct_page(tmp_path):
    pdf = build_five_page_invoice(tmp_path / "invoice.pdf")
    result = process_pdf(DUMMY_ID, pdf, pdf.name)

    texts = [page.text for page in result.pages]
    assert MARKER_TEXT in texts[0]
    assert "Widget A" in texts[1]
    assert "Widget C" in texts[2]
    assert "CGST @ 9%" in texts[3]
    assert "Grand Total" in texts[4]

    assert any(word.text == "Widget" for word in result.pages[1].words)
    assert not any(word.text == "Widget" for word in result.pages[0].words)
    assert any(word.text == "29ABCDE1234F1Z5" for word in result.pages[4].words)


def test_known_text_bbox_matches_insertion_point(tmp_path):
    """The marker was inserted at a known point; its box must contain it."""
    pdf = build_five_page_invoice(tmp_path / "invoice.pdf")
    result = process_pdf(DUMMY_ID, pdf, pdf.name)

    marker = next(word for word in result.pages[0].words if word.text == MARKER_TEXT)
    expected_x = MARKER_ORIGIN[0] / 595.0
    expected_y = MARKER_ORIGIN[1] / 842.0

    assert marker.bbox[0] == pytest.approx(expected_x, abs=0.02)
    assert marker.bbox[1] == pytest.approx(78.5 / 842.0, abs=0.02)
    assert marker.bbox[0] <= expected_x <= marker.bbox[2]
    assert marker.bbox[1] <= expected_y <= marker.bbox[3]


def test_rotated_page_coordinates_are_in_visible_space(tmp_path):
    """Rotated word boxes must be relative to the rotated (visible) page rect."""
    pdf = build_rotated_pdf(90, tmp_path / "rotated.pdf")
    result = process_pdf(DUMMY_ID, pdf, pdf.name)

    page = result.pages[0]
    assert page.rotation == 90
    assert page.width == pytest.approx(842.0)
    assert page.height == pytest.approx(595.0)

    marker = next(word for word in page.words if word.text == MARKER_TEXT)
    assert 0.85 < marker.bbox[0] < 0.92
    assert 0.10 < marker.bbox[1] < 0.15
    assert marker.bbox[2] > marker.bbox[0]
    assert marker.bbox[3] > marker.bbox[1]
    assert all(0.0 <= value <= 1.0 for value in marker.bbox)


def test_no_native_text_page_is_marked_not_rejected(tmp_path):
    pdf = build_no_text_pdf(tmp_path / "no_text.pdf")
    result = process_pdf(DUMMY_ID, pdf, pdf.name)

    assert result.status == "processed"
    assert result.pages[0].extraction_status == "no_native_text"
    assert result.pages[0].words == []
    assert result.warnings
