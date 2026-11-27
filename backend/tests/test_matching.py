"""Phase 4: deterministic source matching and grounding tests."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.schemas.extraction import InvoiceExtraction
from app.schemas.invoice import PageProcessingResult, WordBox
from app.services import gemini_service
from app.services.matching_service import ground_extraction
from tests.fixtures.generate_fixtures import (  # noqa: E402
    build_five_page_invoice,
    build_hybrid_pdf,
    build_scanned_invoice,
)


def _words(items, page=1, block=0, line=0):
    return [
        WordBox(
            text=text,
            bbox=[x, y, x + width, y + height],
            page_number=page,
            word_index=index,
            block_number=block,
            line_number=line,
            source=source,
        )
        for index, (text, x, y, width, height, source) in enumerate(items)
    ]


def _page(words, page=1, rotation=0):
    return PageProcessingResult(
        page_number=page,
        width=595,
        height=842,
        rotation=rotation,
        text="",
        words=words,
        word_count=len(words),
    )


def _extraction(payload):
    return InvoiceExtraction.model_validate(payload)


def test_exact_multiword_match_and_combined_bbox():
    page = _page(
        _words([("SHARMA", 0.1, 0.2, 0.08, 0.02, "native"),
                ("TRADERS", 0.19, 0.2, 0.09, 0.02, "native")])
    )
    result = ground_extraction(_extraction({"seller": {"name": "SHARMA TRADERS"}}), [page])
    field = result.fields["seller.name"]
    assert field.status == "matched"
    assert field.page == 1
    assert field.bbox == [0.1, 0.2, 0.28, 0.22]
    assert field.matched_text == "SHARMA TRADERS"


def test_whitespace_and_punctuation_normalization():
    page = _page(_words([("ABC", 0.1, 0.1, 0.05, 0.02, "native"),
                         ("Ltd.", 0.16, 0.1, 0.06, 0.02, "native")]))
    result = ground_extraction(_extraction({"seller": {"name": "  ABC   LTD  "}}), [page])
    assert result.fields["seller.name"].status == "matched"


def test_identifier_is_matched_strictly():
    gstin = "27AAAFS0001A1Z5"
    page = _page(_words([("GSTIN:", 0.1, 0.1, 0.06, 0.02, "native"),
                         (gstin, 0.2, 0.1, 0.12, 0.02, "native")]))
    result = ground_extraction(
        _extraction({"seller": {"gstin": gstin, "pan": "AAAFS0001A"}}), [page]
    )
    assert result.fields["seller.gstin"].status == "matched"
    assert result.fields["seller.pan"].status == "unmatched"


def test_distinct_identifiers_are_not_equivalent():
    page = _page(_words([("27AAAFS0001A1Z5", 0.1, 0.1, 0.12, 0.02, "native")]))
    result = ground_extraction(
        _extraction({"seller": {"gstin": "27AAAFS0001A1Z6"}}), [page]
    )
    assert result.fields["seller.gstin"].status == "unmatched"


def test_numeric_and_currency_formatting():
    page = _page(_words([("₹1,23,456.75", 0.6, 0.8, 0.16, 0.02, "native")]))
    result = ground_extraction(
        _extraction({"totals": {"grand_total": "123456.75"}}), [page]
    )
    field = result.fields["totals.grand_total"]
    assert field.status == "matched"
    assert field.method == "numeric"


def test_percentage_matching():
    page = _page(_words([("18%", 0.7, 0.3, 0.04, 0.02, "native")]))
    result = ground_extraction(_extraction({"line_items": [{"tax_rate": "18"}]}), [page])
    assert result.fields["line_items.1.tax_rate"].status == "matched"


def test_multiline_sequence_match():
    words = _words(
        [("VERMA", 0.1, 0.2, 0.07, 0.02, "native"),
         ("INDUSTRIES", 0.1, 0.25, 0.1, 0.02, "native")]
    )
    page = _page(words)
    result = ground_extraction(
        _extraction({"buyer": {"name": "VERMA INDUSTRIES"}}), [page]
    )
    field = result.fields["buyer.name"]
    assert field.status == "matched"
    assert field.bbox[1] < field.bbox[3]


def test_unicode_multilingual_matching():
    for token in ("नमस्ते", "महाराष्ट्र", "ગુજરાત"):
        page = _page(_words([(token, 0.1, 0.1, 0.1, 0.02, "ocr")]))
        field = ground_extraction(
            _extraction({"seller": {"name": token}}), [page]
        ).fields["seller.name"]
        assert field.status == "matched", token


def test_multiple_candidates_are_ambiguous():
    words = _words(
        [("INV/2026/01", 0.1, 0.1, 0.1, 0.02, "native"),
         ("INV/2026/01", 0.1, 0.5, 0.1, 0.02, "native")]
    )
    page = _page(words)
    result = ground_extraction(
        _extraction({"invoice_metadata": {"invoice_number": "INV/2026/01"}}), [page]
    )
    field = result.fields["invoice_metadata.invoice_number"]
    assert field.status == "ambiguous"
    assert field.bbox is None
    assert field.candidates == 2


def test_null_value_is_not_found_and_missing_source_is_unmatched():
    page = _page([])
    result = ground_extraction(
        _extraction({"seller": {"pan": None}, "buyer": {"name": "ABSENT"}}), [page]
    )
    assert result.fields["seller.pan"].status == "not_found"
    assert result.fields["seller.pan"].value is None
    assert result.fields["buyer.name"].status == "unmatched"
    assert result.fields["buyer.name"].value == "ABSENT"
    assert result.fields["buyer.name"].bbox is None


def test_coordinates_are_clamped_and_page_number_preserved():
    page = _page(
        _words([("TOTAL", 0.98, 0.99, 0.08, 0.05, "native")], page=2),
        page=2,
        rotation=90,
    )
    result = ground_extraction(
        _extraction({"invoice_metadata": {"invoice_type": "TOTAL"}}), [page]
    )
    field = result.fields["invoice_metadata.invoice_type"]
    assert field.status == "matched"
    assert field.page == 2
    assert all(0.0 <= value <= 1.0 for value in field.bbox)
    assert field.bbox[0] < field.bbox[2] and field.bbox[1] < field.bbox[3]


def test_line_item_fields_use_row_scoping():
    words = _words([
        ("Widget", 0.1, 0.2, 0.06, 0.02, "native"),
        ("A", 0.17, 0.2, 0.02, 0.02, "native"),
        ("100.00", 0.7, 0.2, 0.08, 0.02, "native"),
        ("Widget", 0.1, 0.3, 0.06, 0.02, "native"),
        ("B", 0.17, 0.3, 0.02, 0.02, "native"),
        ("200.00", 0.7, 0.3, 0.08, 0.02, "native"),
    ])
    page = _page(words)
    extraction = _extraction(
        {"line_items": [
            {"sr_no": 1, "description": "Widget A", "rate": "100.00"},
            {"sr_no": 2, "description": "Widget B", "rate": "200.00"},
        ]}
    )
    result = ground_extraction(extraction, [page])
    assert result.fields["line_items.1.rate"].status == "matched"
    assert 0.2 <= result.fields["line_items.1.rate"].bbox[1] <= 0.23
    assert result.fields["line_items.2.rate"].status == "matched"
    assert 0.3 <= result.fields["line_items.2.rate"].bbox[1] <= 0.33
    # Cross-row association must not occur.
    assert result.fields["line_items.1.rate"].bbox[1] < 0.25


def test_multi_page_matching_keeps_correct_page():
    page1 = _page(_words([("PAGEONE", 0.1, 0.1, 0.1, 0.02, "native")]), page=1)
    page2 = _page(_words([("PAGETWO", 0.1, 0.1, 0.1, 0.02, "native")]), page=2)
    result = ground_extraction(
        _extraction({"seller": {"name": "PAGETWO"}}), [page1, page2]
    )
    field = result.fields["seller.name"]
    assert field.status == "matched"
    assert field.page == 2


@pytest.mark.parametrize(
    ("builder", "language"),
    [
        (build_five_page_invoice, None),
        (build_scanned_invoice, "eng"),
        (build_hybrid_pdf, "eng"),
    ],
)
def test_workflow_for_digital_scanned_and_hybrid(
    monkeypatch, tmp_path, client: TestClient, builder, language
):
    payload = {
        "invoice_metadata": {"invoice_number": "TEST/001", "invoice_date": "12/11/2026"},
        "seller": {"name": "SHARMA TRADERS"},
        "totals": {"grand_total": "100.00"},
    }
    fake = SimpleNamespace(
        interactions=SimpleNamespace(
            create=lambda **_kwargs: SimpleNamespace(output_text=json.dumps(payload))
        )
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.setattr(gemini_service, "get_client", lambda: fake)

    pdf = builder(tmp_path / "invoice.pdf")
    url = "/api/invoices/upload" + (("?ocr_language=" + language) if language else "")
    upload = client.post(
        url, files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")}
    )
    assert upload.status_code == 200
    document_id = upload.json()["document_id"]
    extraction = client.post(f"/api/invoices/{document_id}/extract")
    assert extraction.status_code == 200
    assert extraction.json()["grounding"]["summary"]["total"] > 0
    results = client.get(f"/api/invoices/{document_id}/results")
    assert results.json()["grounding"] == extraction.json()["grounding"]
    assert client.get(f"/api/invoices/{document_id}/file").content == pdf.read_bytes()


def test_api_exposes_grounding_and_repeated_extraction_is_idempotent(
    monkeypatch, tmp_path, client: TestClient
):
    payload = {
        "invoice_metadata": {"invoice_number": "AB-42", "invoice_date": "12/11/2026"},
        "seller": {"name": "SHARMA TRADERS"},
        "line_items": [{"sr_no": 1, "description": "WIDGET", "rate": "100.00"}],
    }
    fake = SimpleNamespace(
        interactions=SimpleNamespace(
            create=lambda **_kwargs: SimpleNamespace(output_text=json.dumps(payload))
        )
    )
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.setattr(gemini_service, "get_client", lambda: fake)

    pdf = build_five_page_invoice(tmp_path / "invoice.pdf")
    upload = client.post(
        "/api/invoices/upload",
        files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")},
    )
    document_id = upload.json()["document_id"]
    first = client.post(f"/api/invoices/{document_id}/extract")
    assert first.status_code == 200
    grounding = first.json()["grounding"]
    assert grounding is not None
    assert grounding["summary"]["total"] > 0
    assert first.json()["extraction"]["seller"]["name"] == "SHARMA TRADERS"

    results = client.get(f"/api/invoices/{document_id}/results")
    assert results.status_code == 200
    assert results.json()["grounding"] == grounding

    again = client.post(f"/api/invoices/{document_id}/extract")
    assert again.status_code == 200
    assert again.json()["grounding"] == grounding
    assert client.get(f"/api/invoices/{document_id}/file").content == pdf.read_bytes()
