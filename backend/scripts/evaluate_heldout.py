"""Compare stored held-out predictions with original ground-truth JSON.

Uses the documented mapping layer in app.evaluation.gt_mapping. The dataset is
read-only; results are written under backend/.eval/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.evaluation.gt_mapping import compare_extractions, map_ground_truth  # noqa: E402
from app.schemas.extraction import InvoiceExtraction  # noqa: E402

PROJECT_ROOT = BACKEND_DIR.parent
DATASET = PROJECT_ROOT / "test_data_v1.1"
PREDICTIONS = BACKEND_DIR / ".eval" / "heldout_predictions.json"
OUTPUT = BACKEND_DIR / ".eval" / "heldout_metrics.json"

FIELDS = [
    "invoice_fields_present",
    "invoice_fields_present_exact",
    "invoice_fields_absent",
    "missing_fields_correct",
    "line_items_expected",
    "line_items_predicted",
    "line_items_row_exact",
    "line_item_fields_total",
    "line_item_fields_exact",
    "monetary_fields_total",
    "monetary_fields_exact",
]


def main() -> None:
    records = json.loads(PREDICTIONS.read_text(encoding="utf-8"))
    report = {"per_document": {}, "totals": {field: 0 for field in FIELDS}}
    for record in records:
        document_id = record["document_id"]
        gt = json.loads(
            (DATASET / "ground_truth" / f"{document_id}.json").read_text(encoding="utf-8")
        )
        expected = map_ground_truth(gt)
        actual = InvoiceExtraction.model_validate(record["prediction"])
        metrics = compare_extractions(expected, actual)
        report["per_document"][document_id] = metrics
        for field in FIELDS:
            report["totals"][field] += metrics[field]
        print(document_id, json.dumps(metrics, sort_keys=True))

    totals = report["totals"]
    totals["invoice_field_accuracy"] = (
        round(totals["invoice_fields_present_exact"] / totals["invoice_fields_present"], 4)
        if totals["invoice_fields_present"]
        else None
    )
    totals["missing_field_detection_accuracy"] = (
        round(totals["missing_fields_correct"] / totals["invoice_fields_absent"], 4)
        if totals["invoice_fields_absent"]
        else None
    )
    totals["line_item_field_accuracy"] = (
        round(totals["line_item_fields_exact"] / totals["line_item_fields_total"], 4)
        if totals["line_item_fields_total"]
        else None
    )
    totals["monetary_field_accuracy"] = (
        round(totals["monetary_fields_exact"] / totals["monetary_fields_total"], 4)
        if totals["monetary_fields_total"]
        else None
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("TOTALS", json.dumps(totals, sort_keys=True))


if __name__ == "__main__":
    main()
