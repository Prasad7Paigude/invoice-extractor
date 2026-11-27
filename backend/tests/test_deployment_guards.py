"""Process-local deployment safeguards: rate limits and bounded storage."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.errors import RateLimitError
from app.core.rate_limit import reset_for_tests, check_upload
from app.services.storage_service import store
from tests.fixtures.generate_fixtures import build_five_page_invoice


def test_upload_rate_limit_returns_structured_429(monkeypatch, tmp_path, client: TestClient):
    reset_for_tests()
    monkeypatch.setattr(settings, "upload_rate_per_minute", 1)
    pdf = build_five_page_invoice(tmp_path / "invoice.pdf")
    files = {"file": (pdf.name, pdf.read_bytes(), "application/pdf")}
    assert client.post("/api/invoices/upload", files=files).status_code == 200
    response = client.post("/api/invoices/upload", files=files)
    assert response.status_code == 429
    assert response.json()["error_code"] == "rate_limit_exceeded"
    reset_for_tests()


def test_rate_limit_helper_is_process_local():
    reset_for_tests()
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(settings, "upload_rate_per_minute", 1)
    check_upload("ip-a")
    with pytest.raises(RateLimitError):
        check_upload("ip-a")
    check_upload("ip-b")  # a different key is unaffected
    monkeypatch.undo()
    reset_for_tests()


def test_storage_registry_is_bounded(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "max_stored_documents", 2)
    store.clear()
    pdf = build_five_page_invoice(tmp_path / "invoice.pdf").read_bytes()
    first = store.save_bytes(pdf, "a.pdf").document_id
    second = store.save_bytes(pdf, "b.pdf").document_id
    third = store.save_bytes(pdf, "c.pdf").document_id
    assert set(store._documents) == {second, third}
    assert first not in store._documents
    assert not (store.storage_dir / f"{first}.pdf").exists()
    store.clear()
