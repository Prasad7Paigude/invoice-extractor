"""Collect bounded Gemini predictions for the six DEVELOPMENT documents only.

Held-out documents are never collected here. Output is written outside the
dataset under backend/.eval/. Run explicitly; never from pytest.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.gemini_service import extract_invoice  # noqa: E402
from app.services.pdf_service import process_pdf  # noqa: E402

PROJECT_ROOT = BACKEND_DIR.parent
DATASET = PROJECT_ROOT / "test_data_v1.1"
OUTPUT_DIR = BACKEND_DIR / ".eval"
OUTPUT = OUTPUT_DIR / "dev_predictions.json"

CASES = [
    ("INV-01", "INV-01_english_digital.pdf", None),
    ("INV-02", "INV-02_english_hindi.pdf", None),
    ("INV-03", "INV-03_english_marathi.pdf", None),
    ("INV-04", "INV-04_english_gujarati.pdf", None),
    ("INV-06", "INV-06_english_marathi_scanned.pdf", "eng+mar"),
    ("INV-09", "INV-09_rounding_test.pdf", None),
]


def main() -> None:
    predictions = []
    for document_id, filename, language in CASES:
        path = DATASET / "invoices" / filename
        pages = process_pdf(
            document_id, path, filename, ocr_language=language
        ).pages
        extraction = extract_invoice(pages, filename)
        predictions.append(
            {
                "document_id": document_id,
                "filename": filename,
                "prediction": extraction.model_dump(mode="json"),
            }
        )
        print(f"{document_id}: pages={len(pages)}, items={len(extraction.line_items)}")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(predictions, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"saved {len(predictions)} development predictions")


if __name__ == "__main__":
    main()
