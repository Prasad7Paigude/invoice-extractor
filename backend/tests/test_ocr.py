"""Phase 2: OCR pipeline, multilingual support, and unified word extraction."""

from __future__ import annotations

import pytest

from app.core.config import settings
from app.core.errors import (
    OCRConfigurationError,
    OCRProcessingError,
    OCRUnavailableError,
    PageRenderError,
)
from app.services import ocr_service
from app.services.pdf_service import process_pdf
from tests.fixtures.generate_fixtures import (
    build_blank_pdf,
    build_different_size_scanned_pdf,
    build_hybrid_pdf,
    build_multilingual_pdf,
    build_rotated_scanned_pdf,
    build_scanned_invoice,
    build_short_native_pdf,
)

DUMMY_ID = "b" * 32


def _assert_valid_words(words) -> None:
    for word in words:
        assert word.page_number == 1
        assert word.source == "ocr"
        assert word.word_index >= 0
        assert len(word.bbox) == 4
        assert all(0.0 <= value <= 1.0 for value in word.bbox)
        assert word.bbox[0] < word.bbox[2]
        assert word.bbox[1] < word.bbox[3]
        assert word.confidence is None or 0.0 <= word.confidence <= 1.0


def _has_parts(text: str, token: str) -> bool:
    return all(part in text for part in token.replace("/", "-").split("-"))


def test_scanned_pdf_uses_ocr_and_returns_word_boxes(tmp_path):
    pdf = build_scanned_invoice(tmp_path / "scan.pdf")
    result = process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="eng")
    page = result.pages[0]

    assert result.page_count == 1
    assert page.extraction_method == "ocr"
    assert page.extraction_status == "success"
    assert page.words
    assert page.word_count == len(page.words)
    assert _has_parts(page.text, "INV/2026/SCAN")
    assert page.ocr_language == "eng"
    assert page.ocr_dpi == 300
    assert page.ocr_confidence_avg is not None
    _assert_valid_words(page.words)
    assert [word.word_index for word in page.words] == list(range(len(page.words)))


def test_hybrid_pdf_selects_method_per_page(tmp_path):
    pdf = build_hybrid_pdf(tmp_path / "hybrid.pdf")
    result = process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="eng")

    assert [page.extraction_method for page in result.pages] == [
        "native", "ocr", "native"
    ]
    assert [page.page_number for page in result.pages] == [1, 2, 3]
    assert result.pages[0].words[0].source == "native"
    assert result.pages[1].words[0].source == "ocr"
    assert result.pages[2].words[0].source == "native"
    assert _has_parts(result.pages[1].text, "INV/2026/HYB2")
    assert set(result.pages[0].words[0].model_dump()) == set(
        result.pages[1].words[0].model_dump()
    )


def _assert_language_content(text: str, expectation: str) -> None:
    """A single-script Tesseract model reads its own script, not Latin tokens."""
    kind, _, value = expectation.partition(":")
    if kind == "token":
        assert _has_parts(text, value), (expectation, text[:120])
    elif kind == "devanagari":
        assert any("\u0900" <= char <= "\u097f" for char in text), text[:120]
    elif kind == "arabic":
        assert any("\u0600" <= char <= "\u06ff" for char in text), text[:120]
    else:
        raise AssertionError(f"unknown expectation: {expectation}")


@pytest.mark.parametrize(
    ("fixture_key", "language", "expectation"),
    [
        ("eng", "eng", "token:INV-ENG-42"),
        ("hin", "hin", "devanagari:"),
        ("mar", "mar", "devanagari:"),
        ("deu", "deu", "token:INV-DEU-42"),
        ("ara", "ara", "arabic:"),
        ("mixed", "eng+hin", "token:INV-MIX-42"),
        ("hin", "eng+hin", "token:INV-HIN-42"),
        ("mar", "eng+mar", "token:INV-MAR-42"),
        ("eng", "eng+deu", "token:INV-ENG-42"),
        ("eng", "eng+fra", "token:INV-ENG-42"),
        ("eng", "eng+ara", "token:INV-ENG-42"),
        ("eng", "eng+tam", "token:INV-ENG-42"),
    ],
)
def test_multilingual_ocr_configurations(tmp_path, fixture_key, language, expectation):
    pdf = build_multilingual_pdf(fixture_key, tmp_path / f"{language.replace('+', '_')}.pdf")
    result = process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language=language)
    page = result.pages[0]

    assert page.extraction_method == "ocr"
    assert page.ocr_language == language
    assert page.words
    _assert_language_content(page.text, expectation)
    _assert_valid_words(page.words)


def test_whitespace_language_separator_is_normalized():
    assert ocr_service.validate_language("eng hin") == "eng+hin"
    assert ocr_service.validate_language("eng+mar") == "eng+mar"


def test_invalid_ocr_language_is_rejected(tmp_path):
    pdf = build_scanned_invoice(tmp_path / "scan.pdf")
    with pytest.raises(OCRConfigurationError):
        process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="not_a_language")


def test_missing_tesseract_is_reported(tmp_path, monkeypatch):
    pdf = build_scanned_invoice(tmp_path / "scan.pdf")
    monkeypatch.setattr(settings, "tesseract_cmd", str(tmp_path / "missing_tesseract.exe"))
    with pytest.raises(OCRUnavailableError):
        process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="eng")


def test_ocr_execution_failure_is_reported(tmp_path, monkeypatch):
    pdf = build_scanned_invoice(tmp_path / "scan.pdf")

    def broken(*_args, **_kwargs):
        raise RuntimeError("simulated OCR failure")

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", broken)
    with pytest.raises(OCRProcessingError):
        process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="eng")


def test_page_render_failure_is_reported():
    class FailingPage:
        def get_pixmap(self, **_kwargs):
            raise RuntimeError("simulated render failure")

    # extract_words only needs get_pixmap from the page object, so a small stub
    # isolates the render path without patching PyMuPDF globally.
    with pytest.raises(PageRenderError):
        ocr_service.extract_words(FailingPage(), 1, "eng")


def test_rotated_scanned_coordinates_match_visible_page(tmp_path):
    pdf = build_rotated_scanned_pdf(90, tmp_path / "rotated_scan.pdf")
    page = process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="eng").pages[0]

    assert page.rotation == 90
    assert page.width == pytest.approx(595.0)
    assert page.height == pytest.approx(842.0)
    assert page.words

    marker = next((word for word in page.words if "MARKER" in word.text), None)
    assert marker is not None
    assert 0.03 < marker.bbox[0] < 0.30
    assert 0.03 < marker.bbox[1] < 0.30
    _assert_valid_words(page.words)


def test_non_a4_page_dimensions_are_normalized(tmp_path):
    pdf = build_different_size_scanned_pdf(tmp_path / "custom.pdf")
    result = process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="eng")
    page = result.pages[0]

    assert page.width == pytest.approx(400.0)
    assert page.height == pytest.approx(600.0)
    marker = next((word for word in page.words if "MARKER" in word.text), None)
    assert marker is not None
    assert 0.03 < marker.bbox[0] < 0.25
    assert 0.03 < marker.bbox[1] < 0.25
    _assert_valid_words(page.words)


def test_blank_page_uses_no_extraction(tmp_path):
    pdf = build_blank_pdf(tmp_path / "blank.pdf")
    page = process_pdf(DUMMY_ID, pdf, pdf.name).pages[0]

    assert page.extraction_method == "none"
    assert page.extraction_status == "empty"
    assert page.words == []


def test_short_native_page_is_not_ocrd(tmp_path):
    pdf = build_short_native_pdf(tmp_path / "short.pdf")
    page = process_pdf(DUMMY_ID, pdf, pdf.name).pages[0]

    assert page.extraction_method == "native"
    assert page.ocr_language is None
    assert page.words
    assert all(word.source == "native" and word.confidence is None for word in page.words)


def _fake_ocr_data(texts, confs, *, widths=None, heights=None):
    count = len(texts)
    return {
        "text": texts,
        "left": [10] * count,
        "top": [10] * count,
        "width": widths or [50] * count,
        "height": heights or [20] * count,
        "conf": confs,
        "block_num": [0] * count,
        "par_num": [0] * count,
        "line_num": [0] * count,
        "word_num": list(range(count)),
    }


def test_low_confidence_word_is_retained(tmp_path, monkeypatch):
    """A valid word must not disappear merely because Tesseract scored it low."""
    pdf = build_scanned_invoice(tmp_path / "scan.pdf")
    fake = _fake_ocr_data(
        ["", "LOWCONF", "ZEROAREA"],
        [-1, 12, 80],
        widths=[0, 50, 0],
        heights=[0, 20, 20],
    )
    monkeypatch.setattr(
        ocr_service.pytesseract, "image_to_data", lambda *_a, **_k: fake
    )
    page = process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="eng").pages[0]

    assert [word.text for word in page.words] == ["LOWCONF"]
    assert page.words[0].confidence == 0.12
    assert page.words[0].source == "ocr"
    assert page.ocr_confidence_avg == pytest.approx(0.12)


def test_invalid_ocr_confidences_become_null(tmp_path, monkeypatch):
    pdf = build_scanned_invoice(tmp_path / "scan.pdf")
    fake = _fake_ocr_data(["", "NOISE", "VALID", "HIGH"], [-1, -1, 90, 150])
    monkeypatch.setattr(
        ocr_service.pytesseract, "image_to_data", lambda *_a, **_k: fake
    )
    page = process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="eng").pages[0]

    assert [word.text for word in page.words] == ["NOISE", "VALID", "HIGH"]
    assert [word.confidence for word in page.words] == [None, 0.9, None]
    assert page.ocr_confidence_avg == pytest.approx(0.9)


def test_upload_scanned_pdf_through_api(client, tmp_path):
    pdf = build_scanned_invoice(tmp_path / "scan.pdf")
    response = client.post(
        "/api/invoices/upload?ocr_language=eng",
        files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["pages"][0]["extraction_method"] == "ocr"
    assert body["pages"][0]["words"]

    document_id = body["document_id"]
    assert client.get(f"/api/invoices/{document_id}/results").json() == body
    file_response = client.get(f"/api/invoices/{document_id}/file")
    assert file_response.status_code == 200
    assert file_response.content == pdf.read_bytes()
