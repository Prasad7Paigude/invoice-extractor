"""Collect at most three live Gemini predictions for held-out evaluation.

Run explicitly; never from pytest. Only document_id, filename and counts are
printed. Predictions are stored outside the dataset directory.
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
OUTPUT = OUTPUT_DIR / "heldout_predictions.json"

# Held-out documents only; one digital, one scanned, one hybrid.
CASES = [
    ("INV-05", "INV-05_english_hindi_scanned.pdf", "eng+hin"),
    ("INV-07", "INV-07_multilingual_hybrid.pdf", "eng+hin+guj"),
    ("INV-08", "INV-08_complex_multipage.pdf", "eng"),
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
        print(
            f"{document_id}: pages={len(pages)}, items={len(extraction.line_items)}"
        )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(predictions, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"saved predictions for {len(predictions)} documents")


if __name__ == "__main__":
    main()
