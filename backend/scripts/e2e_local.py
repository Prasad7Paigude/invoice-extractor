"""Local end-to-end workflow over all nine dataset PDFs.

Gemini extraction is mocked with the frozen Phase 6 predictions; no live API
calls or ground truth are used. Upload, OCR/native processing, grounding,
results retrieval and PDF retrieval use the real application.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.schemas.extraction import InvoiceExtraction  # noqa: E402
from app.services import gemini_service  # noqa: E402

PROJECT_ROOT = BACKEND_DIR.parent
DATASET = PROJECT_ROOT / "test_data_v1.1"
EVAL = BACKEND_DIR / ".eval"
LANGUAGES = {
    "INV-05": "eng+hin",
    "INV-06": "eng+mar",
    "INV-07": "eng+hin+guj",
}


def main() -> None:
    logging.disable(logging.INFO)
    predictions: dict[str, dict] = {}
    for name in ("dev_predictions.json", "heldout_predictions.json"):
        for record in json.loads((EVAL / name).read_text(encoding="utf-8")):
            predictions[record["document_id"]] = record["prediction"]

    with TestClient(app) as client:
        for pdf in sorted((DATASET / "invoices").glob("*.pdf")):
            document_id = pdf.name[:6]
            language = LANGUAGES.get(document_id)
            url = "/api/invoices/upload" + (("?ocr_language=" + language) if language else "")
            upload = client.post(
                url, files={"file": (pdf.name, pdf.read_bytes(), "application/pdf")}
            )
            assert upload.status_code == 200, (pdf.name, upload.text)
            uid = upload.json()["document_id"]

            def fake_extract(_pages, _filename=None, model=None, _id=document_id):
                return InvoiceExtraction.model_validate(predictions[_id])

            with patch.object(gemini_service, "extract_invoice", side_effect=fake_extract):
                extraction = client.post(f"/api/invoices/{uid}/extract")
            assert extraction.status_code == 200, (pdf.name, extraction.text)
            body = extraction.json()
            assert body["grounding"] is not None
            assert body["extraction"]["invoice_metadata"] is not None

            results = client.get(f"/api/invoices/{uid}/results")
            assert results.status_code == 200
            assert results.json()["extraction_status"] == "completed"
            file_response = client.get(f"/api/invoices/{uid}/file")
            assert file_response.content == pdf.read_bytes()

            print(
                f"{document_id}: pages={upload.json()['page_count']} "
                f"items={len(body['extraction']['line_items'])} ok"
            )

        bad = client.post(
            "/api/invoices/upload",
            files={"file": ("bad.txt", b"not a pdf", "text/plain")},
        )
        assert bad.status_code == 400
        print("invalid PDF rejected")
        print("local E2E complete")


if __name__ == "__main__":
    main()
