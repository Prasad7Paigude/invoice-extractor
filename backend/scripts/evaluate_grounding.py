"""Evaluate Phase 4 grounding against digital-page ground-truth boxes.

Development evaluation uses ground-truth *values* as oracle semantic fields so
matching quality can be measured without new Gemini calls. Held-out coverage uses
the predictions collected in Phase 3; no held-out result is used to tune the
matching engine.

Scanned pages in INV-05/06 and INV-07 P3/P5 have no verified bounding-box ground
truth; predictions there are reported as coverage only, never as accuracy.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.evaluation.gt_mapping import map_ground_truth  # noqa: E402
from app.schemas.extraction import InvoiceExtraction  # noqa: E402
from app.services.matching_service import ground_extraction  # noqa: E402
from app.services.pdf_service import process_pdf  # noqa: E402

PROJECT_ROOT = BACKEND_DIR.parent
DATASET = PROJECT_ROOT / "test_data_v1.1"
EVAL_DIR = BACKEND_DIR / ".eval"
OUTPUT = EVAL_DIR / "grounding_metrics.json"

DEVELOPMENT = [
    ("INV-01", "INV-01_english_digital.pdf", None),
    ("INV-02", "INV-02_english_hindi.pdf", None),
    ("INV-03", "INV-03_english_marathi.pdf", None),
    ("INV-04", "INV-04_english_gujarati.pdf", None),
    ("INV-09", "INV-09_rounding_test.pdf", None),
]
HELD_OUT = [
    ("INV-05", "INV-05_english_hindi_scanned.pdf", "eng+hin"),
    ("INV-07", "INV-07_multilingual_hybrid.pdf", "eng+hin+guj"),
    ("INV-08", "INV-08_complex_multipage.pdf", "eng"),
]


def _iou(a: list[float], b: list[float]) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    intersection = ix * iy
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - intersection
    return intersection / union if union else 0.0


def _gt_boxes(gt: dict[str, Any]) -> dict[str, list[tuple[int, list[float]]]]:
    boxes: dict[str, list[tuple[int, list[float]]]] = {}
    for path, entries in gt.get("field_locations", {}).get("fields", {}).items():
        for entry in entries:
            boxes.setdefault(path, []).append((entry["page"], entry["bbox_normalized"]))
    for item in gt.get("field_locations", {}).get("line_items", []):
        for field, box in item.get("fields", {}).items():
            path = f"line_items.{item['sr_no']}.{field}"
            boxes.setdefault(path, []).append((item["page"], box))
    return boxes


def _load_gt(document_id: str) -> dict[str, Any]:
    return json.loads(
        (DATASET / "ground_truth" / f"{document_id}.json").read_text(encoding="utf-8")
    )


def _pages_for(document_id: str, filename: str, language: str | None):
    return process_pdf(
        document_id, DATASET / "invoices" / filename, filename, ocr_language=language
    ).pages


def _evaluate_boxes(gt: dict[str, Any], grounding, pages) -> dict[str, Any]:
    boxes = _gt_boxes(gt)
    page_source = {
        page.page_number: page.extraction_method for page in pages
    }
    stats = {
        "fields_with_gt_boxes": len(boxes),
        "predicted_matched_for_gt_fields": 0,
        "predicted_unmatched_for_gt_fields": 0,
        "predicted_ambiguous_for_gt_fields": 0,
        "iou_ge_0_5": 0,
        "iou_sum": 0.0,
        "iou_count": 0,
        "predicted_boxes_without_gt_annotation": 0,
        "matched_on_ocr_pages_unvalidated": 0,
    }
    for path, expected_boxes in boxes.items():
        field = grounding.fields.get(path)
        if field is None or field.status != "matched" or field.bbox is None:
            status = field.status if field is not None else "absent"
            key = {
                "unmatched": "predicted_unmatched_for_gt_fields",
                "ambiguous": "predicted_ambiguous_for_gt_fields",
            }.get(status)
            if key:
                stats[key] += 1
            continue
        stats["predicted_matched_for_gt_fields"] += 1
        if page_source.get(field.page) == "ocr":
            stats["matched_on_ocr_pages_unvalidated"] += 1
            continue
        best = max(
            (_iou(field.bbox, box) for page, box in expected_boxes if page == field.page),
            default=0.0,
        )
        stats["iou_sum"] += best
        stats["iou_count"] += 1
        if best >= 0.5:
            stats["iou_ge_0_5"] += 1

    for path, field in grounding.fields.items():
        if field.status == "matched" and path not in boxes:
            stats["predicted_boxes_without_gt_annotation"] += 1
    stats["mean_iou"] = (
        round(stats["iou_sum"] / stats["iou_count"], 4) if stats["iou_count"] else None
    )
    stats.pop("iou_sum")
    return stats


def _coverage(grounding, pages) -> dict[str, Any]:
    source = {page.page_number: page.extraction_method for page in pages}
    result: dict[str, Any] = {}
    for field in grounding.fields.values():
        key = source.get(field.page, "unknown") if field.status == "matched" else "no_page"
        bucket = result.setdefault(key, {"matched": 0, "unmatched": 0,
                                         "ambiguous": 0, "not_found": 0})
        bucket[field.status] += 1
    return result


def main() -> None:
    report: dict[str, Any] = {"development": {}, "held_out": {}}
    for document_id, filename, language in DEVELOPMENT:
        gt = _load_gt(document_id)
        pages = _pages_for(document_id, filename, language)
        extraction = map_ground_truth(gt)
        grounding = ground_extraction(extraction, pages)
        stats = _evaluate_boxes(gt, grounding, pages)
        stats["coverage_by_page_source"] = _coverage(grounding, pages)
        report["development"][document_id] = stats
        print("DEV", document_id, json.dumps(stats, sort_keys=True))

    predictions = {
        record["document_id"]: record
        for record in json.loads(
            (EVAL_DIR / "heldout_predictions.json").read_text(encoding="utf-8")
        )
    }
    for document_id, filename, language in HELD_OUT:
        if document_id not in predictions:
            continue
        pages = _pages_for(document_id, filename, language)
        extraction = InvoiceExtraction.model_validate(predictions[document_id]["prediction"])
        grounding = ground_extraction(extraction, pages)
        stats = _coverage(grounding, pages)
        gt = _load_gt(document_id)
        if _gt_boxes(gt):
            stats["digital_iou"] = _evaluate_boxes(gt, grounding, pages)
        report["held_out"][document_id] = stats
        print("HELD-OUT", document_id, json.dumps(stats, sort_keys=True))

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUTPUT)


if __name__ == "__main__":
    main()
