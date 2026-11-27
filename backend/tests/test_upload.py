"""Upload validation, storage, and retrieval tests."""

from __future__ import annotations

from app.core.config import settings
from app.services import ocr_service
from tests.fixtures.generate_fixtures import (
    build_corrupted_pdf,
    build_five_page_invoice,
    build_invalid_pdf,
    build_no_text_pdf,
    build_password_pdf,
    build_scanned_invoice,
    build_zero_page_pdf,
)


def _upload(client, path, filename=None):
    data = path.read_bytes()
    return client.post(
        "/api/invoices/upload",
        files={"file": (filename or path.name, data, "application/pdf")},
    )


def test_valid_pdf_upload(client):
    response = _upload(client, build_five_page_invoice())
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "processed"
    assert body["page_count"] == 5
    assert len(body["document_id"]) == 32
    assert len(body["pages"]) == 5


def test_non_pdf_extension_is_rejected(client):
    response = client.post(
        "/api/invoices/upload",
        files={"file": ("notes.txt", b"not a pdf", "text/plain")},
    )
    assert response.status_code == 400
    assert response.json()["error_code"] == "invalid_pdf"


def test_invalid_pdf_payload_is_rejected(client):
    response = _upload(client, build_invalid_pdf())
    assert response.status_code == 400
    assert response.json()["error_code"] == "invalid_pdf"


def test_corrupted_pdf_is_rejected(client):
    response = _upload(client, build_corrupted_pdf())
    assert response.status_code == 400
    assert response.json()["error_code"] == "invalid_pdf"


def test_zero_page_pdf_is_rejected(client):
    response = _upload(client, build_zero_page_pdf())
    assert response.status_code == 400
    assert response.json()["error_code"] == "empty_pdf"


def test_password_protected_pdf_is_rejected(client):
    response = _upload(client, build_password_pdf())
    assert response.status_code == 400
    assert response.json()["error_code"] == "password_protected_pdf"


def test_oversized_upload_is_rejected(client, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 1)
    oversized = b"%PDF-1.4\n" + b"x" * (1024 * 1024 + 64)
    response = client.post(
        "/api/invoices/upload",
        files={"file": ("large.pdf", oversized, "application/pdf")},
    )
    assert response.status_code == 413
    assert response.json()["error_code"] == "file_too_large"


def test_page_limit_is_enforced(client, monkeypatch):
    monkeypatch.setattr(settings, "max_pages", 3)
    response = _upload(client, build_five_page_invoice())
    assert response.status_code == 413
    assert response.json()["error_code"] == "page_limit_exceeded"


def test_no_native_text_pdf_is_accepted(client):
    response = _upload(client, build_no_text_pdf())
    assert response.status_code == 200
    body = response.json()
    assert body["page_count"] == 1
    assert body["pages"][0]["extraction_status"] == "no_native_text"
    assert body["pages"][0]["words"] == []
    assert body["warnings"]


def test_invalid_ocr_language_returns_bad_request(client):
    pdf = build_scanned_invoice()
    response = client.post(
        "/api/invoices/upload?ocr_language=not_a_language",
        files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")},
    )
    assert response.status_code == 400
    body = response.json()
    assert body["error_code"] == "ocr_configuration_error"
    assert "unavailable" in body["detail"]
    assert "Traceback" not in body["detail"]
    assert "\\" not in body["detail"]


def test_ocr_execution_failure_remains_server_error(client, monkeypatch):
    def broken(*_args, **_kwargs):
        raise RuntimeError("simulated OCR failure")

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", broken)
    pdf = build_scanned_invoice()
    response = client.post(
        "/api/invoices/upload?ocr_language=eng",
        files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")},
    )
    assert response.status_code == 500
    body = response.json()
    assert body["error_code"] == "ocr_processing_error"
    assert "Traceback" not in body["detail"]


def test_results_endpoint(client):
    upload = _upload(client, build_five_page_invoice()).json()
    document_id = upload["document_id"]
    response = client.get(f"/api/invoices/{document_id}/results")
    assert response.status_code == 200
    assert response.json() == upload


def test_unknown_document_returns_404(client):
    response = client.get("/api/invoices/0123456789abcdef0123456789abcdef/results")
    assert response.status_code == 404
    assert response.json()["error_code"] == "document_not_found"


def test_invalid_document_id_is_rejected(client):
    response = client.get("/api/invoices/not-a-valid-id/results")
    assert response.status_code == 404


def test_original_pdf_can_be_retrieved(client):
    document = build_five_page_invoice()
    document_id = _upload(client, document).json()["document_id"]
    response = client.get(f"/api/invoices/{document_id}/file")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.content.startswith(b"%PDF-")
    assert response.content == document.read_bytes()
