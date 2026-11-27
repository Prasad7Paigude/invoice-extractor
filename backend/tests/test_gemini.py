"""Phase 3 tests. All Gemini calls here are mocked; no live inference."""

from __future__ import annotations

import json
import os
import pathlib
import sys
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = pathlib.Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings  # noqa: E402
from app.core.errors import (  # noqa: E402
    GeminiConfigurationError,
    GeminiRateLimitError,
    GeminiTimeoutError,
    GeminiUpstreamError,
    InvalidModelOutputError,
)
from app.evaluation.gt_mapping import compare_extractions, map_ground_truth  # noqa: E402
from app.services import gemini_service  # noqa: E402
from app.services.gemini_prompt import build_extraction_prompt  # noqa: E402
from app.services.pdf_service import process_pdf  # noqa: E402
from tests.fixtures.generate_fixtures import (  # noqa: E402
    build_five_page_invoice,
    build_hybrid_pdf,
    build_multilingual_pdf,
)

DATASET = BACKEND_DIR.parent / "test_data_v1.1"
DUMMY_ID = "d" * 32


@pytest.fixture
def payload() -> dict:
    return {
        "invoice_metadata": {
            "invoice_number": "EXM/2026-27/0101",
            "invoice_date": "12/11/2026",
            "due_date": None,
            "po_number": "PO-SYN-8841",
            "po_date": None,
            "invoice_type": "Tax Invoice",
            "currency": "INR",
            "place_of_supply": "Maharashtra (27)",
            "reverse_charge": "No",
        },
        "seller": {
            "name": "Sahyadri Precision Pvt. Ltd.",
            "address": "Plot F-14, MIDC Bhosari\nPune 411026",
            "gstin": "27AAAFS0001A1Z5",
            "pan": "AAAFS0001A",
            "state": "Maharashtra",
            "state_code": "27",
            "email": None,
            "phone": None,
        },
        "buyer": {
            "name": "Deccan Automation Ltd.",
            "billing_address": "Suite 402, Hinjewadi",
            "shipping_address": None,
            "gstin": "27AABFD0002B1Z3",
            "pan": None,
            "state": "Maharashtra",
            "state_code": "27",
            "email": None,
            "phone": None,
        },
        "line_items": [
            {
                "sr_no": 1,
                "description": "CNC Housing",
                "hsn_sac": "76169990",
                "quantity": "25",
                "unit": "PCS",
                "rate": "1,450.00",
                "discount": "0.00",
                "taxable_value": "36,250.00",
                "tax_rate": "18%",
                "cgst_rate": "9%",
                "cgst_amount": "3,262.50",
                "sgst_rate": "9%",
                "sgst_amount": "3262.50",
                "igst_rate": None,
                "igst_amount": None,
                "cess_rate": None,
                "cess_amount": None,
                "total_amount": "42775.00",
            },
            {
                "sr_no": 2,
                "description": "Sensor",
                "hsn_sac": "85365090",
                "quantity": "40",
                "unit": "NOS",
                "rate": "680.00",
                "discount": "200.00",
                "taxable_value": "27000.00",
                "tax_rate": "18%",
                "cgst_amount": "2430.00",
                "sgst_amount": "2430.00",
                "total_amount": "31860.00",
            },
        ],
        "tax_details": {
            "tax_mode": "CGST_SGST",
            "cgst_total": "9238.50",
            "sgst_total": "9238.50",
            "igst_total": None,
            "cess_total": None,
            "total_tax": "18477.00",
        },
        "totals": {
            "currency": "INR",
            "subtotal": "103250.00",
            "total_taxable_value": "102650.00",
            "other_charges": None,
            "total_tax": "18477.00",
            "pre_rounding_total": "121127.00",
            "round_off": "0.00",
            "grand_total": "1,21,127.00",
            "amount_in_words": {
                "en": "Rupees One Lakh Twenty One Thousand One Hundred Twenty Seven Only"
            },
        },
        "additional_information": {
            "bank_name": "Example National Test Bank",
            "account_number": "0000100100001001",
            "ifsc": "EXMP0001001",
            "upi_id": None,
            "payment_terms": "Net 30 days",
            "notes": None,
            "authorized_signatory": "Authorized Signatory",
        },
    }


class FakeInteractions:
    def __init__(self, responses: list[str], errors: list[Exception] | None = None):
        self.responses = responses
        self.errors = errors or []
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        index = len(self.calls) - 1
        if index < len(self.errors):
            raise self.errors[index]
        return SimpleNamespace(output_text=self.responses[min(index, len(self.responses) - 1)])


def _install_fake(monkeypatch, responses: list[str], errors: list[Exception] | None = None):
    fake = FakeInteractions(responses, errors)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.setattr(gemini_service, "get_client", lambda: SimpleNamespace(interactions=fake))
    monkeypatch.setattr(gemini_service.time, "sleep", lambda _seconds: None)
    return fake


def _pages(tmp_path):
    pdf = build_five_page_invoice(tmp_path / "invoice.pdf")
    return process_pdf(DUMMY_ID, pdf, pdf.name).pages


def test_extract_invoice_validates_structured_response(monkeypatch, tmp_path, payload):
    fake = _install_fake(monkeypatch, [json.dumps(payload)])
    result = gemini_service.extract_invoice(_pages(tmp_path), "invoice.pdf")

    assert result.invoice_metadata.invoice_number == "EXM/2026-27/0101"
    assert result.seller.gstin == "27AAAFS0001A1Z5"
    assert result.buyer.pan is None
    assert len(result.line_items) == 2
    assert result.line_items[0].rate == "1450.00"
    assert result.line_items[0].tax_rate == "18"
    assert result.totals.grand_total == "121127.00"
    assert result.reverse_charge_normalized is False
    assert fake.calls[0]["model"] == settings.gemini_model
    assert fake.calls[0]["timeout"] == float(settings.gemini_timeout_seconds)
    assert "schema" in fake.calls[0]["response_format"]


def test_missing_optional_fields_remain_null(monkeypatch, tmp_path, payload):
    payload["seller"]["email"] = None
    payload["totals"]["other_charges"] = None
    _install_fake(monkeypatch, [json.dumps(payload)])
    result = gemini_service.extract_invoice(_pages(tmp_path))
    assert result.seller.email is None
    assert result.totals.other_charges is None
    assert result.additional_information.upi_id is None


def test_invalid_model_output_is_rejected(monkeypatch, tmp_path):
    _install_fake(monkeypatch, ["{not json"])
    with pytest.raises(InvalidModelOutputError):
        gemini_service.extract_invoice(_pages(tmp_path))


def test_empty_model_response_is_rejected(monkeypatch, tmp_path):
    _install_fake(monkeypatch, [""])
    with pytest.raises(InvalidModelOutputError):
        gemini_service.extract_invoice(_pages(tmp_path))


def test_missing_api_key_is_reported(monkeypatch, tmp_path):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    called = []

    def forbidden(**_kwargs):
        called.append(True)

    monkeypatch.setattr(
        gemini_service,
        "get_client",
        lambda: SimpleNamespace(interactions=SimpleNamespace(create=forbidden)),
    )
    with pytest.raises(GeminiConfigurationError):
        gemini_service.extract_invoice(_pages(tmp_path))
    assert called == []


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (Exception("429 RESOURCE_EXHAUSTED"), GeminiRateLimitError),
        (Exception("request timeout"), GeminiTimeoutError),
        (RuntimeError("upstream failure"), GeminiUpstreamError),
    ],
)
def test_retryable_and_upstream_errors_are_distinguished(
    monkeypatch, tmp_path, error, expected
):
    monkeypatch.setattr(settings, "gemini_max_retries", 2)
    fake = _install_fake(monkeypatch, [""], [error, error, error])
    with pytest.raises(expected):
        gemini_service.extract_invoice(_pages(tmp_path))
    assert len(fake.calls) == 3


def test_invalid_configuration_is_not_retried(monkeypatch, tmp_path):
    fake = _install_fake(
        monkeypatch, [""], [Exception("401 invalid API key")]
    )
    with pytest.raises(GeminiConfigurationError):
        gemini_service.extract_invoice(_pages(tmp_path))
    assert len(fake.calls) == 1


def test_prompt_uses_all_phase2_pages_without_ground_truth(monkeypatch, tmp_path):
    pdf = build_hybrid_pdf(tmp_path / "hybrid.pdf")
    pages = process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="eng").pages
    prompt = build_extraction_prompt(pages, pdf.name)

    assert "PAGE 1" in prompt and "PAGE 2" in prompt and "PAGE 3" in prompt
    assert "extraction native" in prompt and "extraction ocr" in prompt
    assert "@0." in prompt  # normalized bbox context
    assert "DIGITAL@" in prompt and "HYB2@" in prompt
    assert "field_locations" not in prompt
    assert "expected_values" not in prompt


def test_multilingual_prompt_preserves_script(monkeypatch, tmp_path):
    pdf = build_multilingual_pdf("hin", tmp_path / "hindi.pdf")
    pages = process_pdf(DUMMY_ID, pdf, pdf.name, ocr_language="eng+hin").pages
    prompt = build_extraction_prompt(pages)
    assert "PAGE 1" in prompt
    assert any("\u0900" <= ch <= "\u097f" for ch in prompt)


def test_ground_truth_mapping_from_dataset():
    gt = json.loads((DATASET / "ground_truth/INV-01.json").read_text(encoding="utf-8"))
    mapped = map_ground_truth(gt)
    assert mapped.invoice_metadata.invoice_number == "EXM/2026-27/0101"
    assert len(mapped.line_items) == 4
    assert mapped.totals.grand_total == "121127.0"
    assert mapped.reverse_charge_normalized is False
    metrics = compare_extractions(mapped, mapped)
    assert metrics["invoice_fields_present_exact"] == metrics["invoice_fields_present"]
    assert metrics["missing_fields_correct"] == metrics["invoice_fields_absent"]
    assert metrics["line_items_row_exact"] == 4


def test_upload_does_not_call_gemini_and_extract_is_explicit(
    monkeypatch, tmp_path, payload, client: TestClient
):
    fake = _install_fake(monkeypatch, [json.dumps(payload)])
    pdf = build_five_page_invoice(tmp_path / "invoice.pdf")
    upload = client.post(
        "/api/invoices/upload",
        files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")},
    )
    assert upload.status_code == 200
    assert fake.calls == []
    document_id = upload.json()["document_id"]
    assert upload.json()["extraction_status"] == "not_requested"

    response = client.post(f"/api/invoices/{document_id}/extract")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["extraction"]["seller"]["gstin"] == "27AAAFS0001A1Z5"
    assert len(fake.calls) == 1

    results = client.get(f"/api/invoices/{document_id}/results")
    assert results.status_code == 200
    assert results.json()["extraction_status"] == "completed"
    assert results.json()["semantic_extraction"]["invoice_metadata"]["invoice_number"] == "EXM/2026-27/0101"

    file_response = client.get(f"/api/invoices/{document_id}/file")
    assert file_response.status_code == 200
    assert file_response.content == pdf.read_bytes()

    # Repeated extraction is idempotent: no second inference call.
    again = client.post(f"/api/invoices/{document_id}/extract")
    assert again.status_code == 200
    assert again.json()["extraction"] == body["extraction"]
    assert len(fake.calls) == 1


def test_extract_unknown_document_returns_404(client: TestClient):
    response = client.post("/api/invoices/0123456789abcdef0123456789abcdef/extract")
    assert response.status_code == 404
    assert response.json()["error_code"] == "document_not_found"


def test_extract_failure_is_reflected_in_results(
    monkeypatch, tmp_path, client: TestClient
):
    _install_fake(
        monkeypatch,
        [""],
        [Exception("429 RESOURCE_EXHAUSTED")] * (settings.gemini_max_retries + 1),
    )
    pdf = build_five_page_invoice(tmp_path / "invoice.pdf")
    upload = client.post(
        "/api/invoices/upload",
        files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")},
    )
    document_id = upload.json()["document_id"]
    response = client.post(f"/api/invoices/{document_id}/extract")
    assert response.status_code == 429
    assert response.json()["error_code"] == "gemini_rate_limit"
    assert client.get(f"/api/invoices/{document_id}/results").json()["extraction_status"] == "failed"
