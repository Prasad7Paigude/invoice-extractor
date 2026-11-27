"""Final remediation: non-blocking uploads, bounded OCR concurrency and timeouts."""

from __future__ import annotations

import threading
import time

import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.api import routes
from app.core.config import settings
from app.main import app
from app.core.errors import OCRProcessingError, OCRWorkloadExceededError
from app.schemas.invoice import UploadResponse
from app.services import ocr_service
from app.services.pdf_service import process_pdf
from app.services.storage_service import store
from tests.fixtures.generate_fixtures import build_no_text_pdf, build_scanned_invoice


def _blocked_processing(started: threading.Event, release: threading.Event):
    def fake(document_id, path, filename, ocr_language=None):
        started.set()
        release.wait(6)
        return UploadResponse(
            document_id=document_id,
            filename=filename,
            page_count=1,
            status="processed",
            pages=[],
            warnings=[],
        )

    return fake


def _upload(client: TestClient, path):
    return client.post(
        "/api/invoices/upload",
        files={"file": (path.name, path.read_bytes(), "application/pdf")},
    )


def test_health_responds_during_blocking_pdf_processing(monkeypatch, tmp_path):
    started, release = threading.Event(), threading.Event()
    monkeypatch.setattr(routes, "process_pdf", _blocked_processing(started, release))
    pdf = build_scanned_invoice(tmp_path / "scan.pdf")
    result: dict = {}

    with TestClient(app) as client:
        thread = threading.Thread(
            target=lambda: result.update(response=_upload(client, pdf)), daemon=True
        )
        thread.start()
        assert started.wait(3), "upload worker did not start"
        times = []
        for _ in range(3):
            begin = time.monotonic()
            response = client.get("/api/health")
            times.append(time.monotonic() - begin)
            assert response.status_code == 200
        release.set()
        thread.join(8)
        assert "response" in result and result["response"].status_code == 200
        assert max(times) < 1.0, times


def test_heavy_upload_concurrency_is_bounded(monkeypatch, tmp_path):
    started, release = threading.Event(), threading.Event()
    monkeypatch.setattr(routes, "process_pdf", _blocked_processing(started, release))
    pdf = build_scanned_invoice(tmp_path / "scan.pdf")
    result: dict = {}

    with TestClient(app) as client:
        thread = threading.Thread(
            target=lambda: result.update(response=_upload(client, pdf)), daemon=True
        )
        thread.start()
        assert started.wait(3)
        busy = _upload(client, pdf)
        assert busy.status_code == 503
        assert busy.json()["error_code"] == "upload_busy"
        assert busy.headers.get("Retry-After") == "5"
        assert client.get("/api/health").status_code == 200
        release.set()
        thread.join(8)
        assert result["response"].status_code == 200
        # Slot released after success: another upload can proceed.
        again = _upload(client, pdf)
        assert again.status_code == 200


def test_upload_slot_released_after_failure(monkeypatch, tmp_path):
    started, release = threading.Event(), threading.Event()

    def failing(*_args, **_kwargs):
        started.set()
        release.wait(6)
        raise ValueError("simulated processing failure")

    monkeypatch.setattr(routes, "process_pdf", failing)
    pdf = build_scanned_invoice(tmp_path / "scan.pdf")
    with TestClient(app) as client:
        thread = threading.Thread(target=lambda: _upload(client, pdf), daemon=True)
        thread.start()
        assert started.wait(3)
        busy = _upload(client, pdf)
        assert busy.status_code == 503
        release.set()
        thread.join(8)
        retry = _upload(client, pdf)
        assert retry.status_code == 500
        assert retry.json()["error_code"] == "internal_error"


def _five_scanned_pages(tmp_path):
    source = pymupdf.open(build_scanned_invoice(tmp_path / "src.pdf"))
    xref = source[0].get_images(full=True)[0][0]
    image = source.extract_image(xref)["image"]
    doc = pymupdf.open()
    for _ in range(5):
        page = doc.new_page(width=595, height=842)
        page.insert_image(page.rect, stream=image)
    target = tmp_path / "five_scanned.pdf"
    doc.save(str(target))
    doc.close()
    source.close()
    return target


def test_ocr_workload_cap_rejects_and_cleans_up(tmp_path):
    store.clear()
    pdf = _five_scanned_pages(tmp_path)
    with pytest.raises(OCRWorkloadExceededError):
        process_pdf("e" * 32, pdf, pdf.name)
    with TestClient(app) as client:
        response = _upload(client, pdf)
    assert response.status_code == 413
    assert response.json()["error_code"] == "ocr_workload_exceeded"
    assert store._documents == {}


def test_ocr_timeout_maps_to_structured_error(monkeypatch, tmp_path):
    seen = {}

    def timed_out(*_args, **_kwargs):
        seen.update(_kwargs)
        raise RuntimeError("Tesseract process timed out")

    monkeypatch.setattr(ocr_service.pytesseract, "image_to_data", timed_out)
    pdf = build_no_text_pdf(tmp_path / "no_text.pdf")
    with pytest.raises(OCRProcessingError, match="timed out"):
        process_pdf("f" * 32, pdf, pdf.name)
    assert seen.get("timeout") == settings.ocr_timeout_seconds
