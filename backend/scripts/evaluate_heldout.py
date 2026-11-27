"""Evaluate stored predictions with raw and normalized metrics.

Uses the documented evaluator v2 mapping layer. Original ground-truth files are
read-only. The script preserves the Phase 3 raw metric names and adds explicit
normalized metrics, annotation-state counts and denominators.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.evaluation.gt_mapping import EVALUATOR_VERSION, compare_extractions, map_ground_truth  # noqa: E402
from app.schemas.extraction import InvoiceExtraction  # noqa: E402

PROJECT_ROOT = BACKEND_DIR.parent
DATASET = PROJECT_ROOT / "test_data_v1.1"
PREDICTIONS = (
    Path(sys.argv[1]) if len(sys.argv) > 1
    else BACKEND_DIR / ".eval" / "heldout_predictions.json"
)
OUTPUT = (
    Path(sys.argv[2]) if len(sys.argv) > 2
    else BACKEND_DIR / ".eval" / "heldout_metrics_v2.json"
)

COUNT_FIELDS = [
    "invoice_fields_present",
    "invoice_fields_present_exact",
    "normalized_invoice_fields_present_exact",
    "invoice_fields_absent",
    "missing_fields_correct",
    "schema_absent_fields",
    "expected_present_null",
    "line_items_expected",
    "line_items_predicted",
    "line_items_row_exact",
    "normalized_line_items_row_exact",
    "line_item_fields_total",
    "line_item_fields_exact",
    "normalized_line_item_fields_exact",
    "monetary_fields_total",
    "monetary_fields_exact",
]


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def main() -> None:
    records = json.loads(PREDICTIONS.read_text(encoding="utf-8"))
    report: dict[str, Any] = {
        "evaluator_version": EVALUATOR_VERSION,
        "denominator_rules": {
            "raw_invoice_field_accuracy": "exact matches / annotated present invoice fields",
            "normalized_invoice_field_accuracy": "field-specific normalized exact / annotated present invoice fields",
            "missing_field_detection": "correct nulls / explicitly-null annotated fields (schema-absent excluded)",
            "line_item_field_accuracy": "exact field matches / annotated present line-item fields",
            "complete_row_accuracy": "rows where all annotated present fields match / expected rows",
            "monetary_accuracy": "exact decimal matches / annotated present monetary fields",
        },
        "per_document": {},
        "totals": {field: 0 for field in COUNT_FIELDS},
    }
    for record in records:
        document_id = record["document_id"]
        gt = json.loads(
            (DATASET / "ground_truth" / f"{document_id}.json").read_text(encoding="utf-8")
        )
        expected = map_ground_truth(gt)
        actual = InvoiceExtraction.model_validate(record["prediction"])
        metrics = compare_extractions(expected, actual, raw_gt=gt)
        report["per_document"][document_id] = metrics
        for field in COUNT_FIELDS:
            report["totals"][field] += metrics[field]
        print(document_id, json.dumps(metrics, sort_keys=True))

    t = report["totals"]
    t["raw_invoice_field_accuracy"] = _ratio(
        t["invoice_fields_present_exact"], t["invoice_fields_present"]
    )
    t["normalized_invoice_field_accuracy"] = _ratio(
        t["normalized_invoice_fields_present_exact"], t["invoice_fields_present"]
    )
    t["missing_field_detection_accuracy"] = _ratio(
        t["missing_fields_correct"], t["invoice_fields_absent"]
    )
    t["raw_line_item_field_accuracy"] = _ratio(
        t["line_item_fields_exact"], t["line_item_fields_total"]
    )
    t["normalized_line_item_field_accuracy"] = _ratio(
        t["normalized_line_item_fields_exact"], t["line_item_fields_total"]
    )
    t["raw_complete_row_accuracy"] = _ratio(
        t["line_items_row_exact"], t["line_items_expected"]
    )
    t["normalized_complete_row_accuracy"] = _ratio(
        t["normalized_line_items_row_exact"], t["line_items_expected"]
    )
    t["monetary_field_accuracy"] = _ratio(
        t["monetary_fields_exact"], t["monetary_fields_total"]
    )
    # Legacy Phase 3 aliases for historical comparison.
    t["invoice_field_accuracy"] = t["raw_invoice_field_accuracy"]
    t["line_item_field_accuracy"] = t["raw_line_item_field_accuracy"]

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("TOTALS", json.dumps(t, sort_keys=True))


if __name__ == "__main__":
    main()
