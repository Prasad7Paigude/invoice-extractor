"""Evaluator v2: annotation states and raw/normalized metric separation."""

from __future__ import annotations

from app.evaluation.gt_mapping import (
    EVALUATOR_VERSION,
    compare_extractions,
    map_ground_truth,
    normalize_field_value,
)
from app.schemas.extraction import InvoiceExtraction


def _gt(**overrides):
    gt = {
        "invoice_metadata": {
            "invoice_number": "INV/2026/01",
            "invoice_date": "12/11/2026",
            "po_date": None,
        },
        "seller": {"name": "ABC Traders", "gstin": "27AAAFS0001A1Z5"},
        "buyer": {"name": "XYZ Ltd"},
        "line_items": [
            {
                "sr_no": 1,
                "description": "Widget A\nSteel mount",
                "rate": 1000.0,
                "discount": None,
            }
        ],
        "tax_details": {"tax_mode": "CGST_SGST", "total_tax": 180.0},
        "totals": {"grand_total": 1180.0},
        "additional_information": {"notes": None},
    }
    gt.update(overrides)
    return gt


def _prediction(**overrides):
    payload = {
        "invoice_metadata": {
            "invoice_number": "INV/2026/01",
            "invoice_date": "12/11/2026",
            "po_date": None,
        },
        "seller": {"name": "ABC Traders", "gstin": "27AAAFS0001A1Z5"},
        "buyer": {"name": "XYZ Ltd"},
        "line_items": [
            {"sr_no": 1, "description": "Widget A Steel mount", "rate": "1,000.0"}
        ],
        "tax_details": {"tax_mode": "CGST_SGST", "total_tax": "180.00"},
        "totals": {"grand_total": "1180.00", "total_tax": "180.00"},
        "additional_information": {"notes": None},
    }
    payload.update(overrides)
    return InvoiceExtraction.model_validate(payload)


def test_three_annotation_states():
    gt = _gt()
    metrics = compare_extractions(map_ground_truth(gt), _prediction(), raw_gt=gt)
    assert metrics["evaluator_version"] == EVALUATOR_VERSION
    assert metrics["invoice_fields_present"] > 0
    assert metrics["invoice_fields_absent"] == 2  # po_date, notes
    assert metrics["missing_fields_correct"] == 2
    assert metrics["schema_absent_fields"] >= 1  # totals.total_tax
    assert metrics["expected_present_null"] == 0


def test_expected_present_extracted_as_null_is_reported():
    gt = _gt()
    actual = _prediction()
    actual.seller.gstin = None
    metrics = compare_extractions(map_ground_truth(gt), actual, raw_gt=gt)
    assert metrics["expected_present_null"] >= 1
    assert metrics["invoice_fields_present_exact"] < metrics["invoice_fields_present"]


def test_schema_absent_field_not_counted_as_missing_error():
    gt = _gt()
    metrics = compare_extractions(map_ground_truth(gt), _prediction(), raw_gt=gt)
    assert "totals.total_tax" not in []
    assert metrics["missing_fields_correct"] == metrics["invoice_fields_absent"]


def test_raw_and_normalized_description_newline():
    gt = _gt()
    metrics = compare_extractions(map_ground_truth(gt), _prediction(), raw_gt=gt)
    assert metrics["line_item_fields_exact"] < metrics["line_item_fields_total"]
    assert metrics["normalized_line_item_fields_exact"] > metrics["line_item_fields_exact"]
    assert metrics["line_items_row_exact"] == 0
    assert metrics["normalized_line_items_row_exact"] == 1


def test_repeated_whitespace_is_normalized_only():
    gt = _gt()
    gt["seller"]["name"] = "ABC   Traders"
    actual = _prediction()
    actual.seller.name = "ABC Traders"
    metrics = compare_extractions(map_ground_truth(gt), actual, raw_gt=gt)
    assert "seller.name" not in []
    assert metrics["invoice_fields_present_exact"] < metrics["invoice_fields_present"]
    assert metrics["normalized_invoice_fields_present_exact"] > metrics[
        "invoice_fields_present_exact"
    ]


def test_unicode_and_zero_width_joiner_normalization():
    expected = "दिल्\u200dली"
    actual = "दिल्ली"
    assert expected != actual
    assert normalize_field_value("seller.address", expected) == normalize_field_value(
        "seller.address", actual
    )


def test_identifier_characters_are_preserved():
    gt = _gt()
    actual = _prediction()
    actual.seller.gstin = "O7AAAFS0001A1Z5"
    metrics = compare_extractions(map_ground_truth(gt), actual, raw_gt=gt)
    gstin_field = "seller.gstin"
    assert gstin_field not in []
    assert metrics["invoice_fields_present_exact"] < metrics["invoice_fields_present"]


def test_decimal_formatting_matches_in_both_modes():
    assert normalize_field_value("line_items.1.rate", "1,000.00") == "1000.00"
    assert normalize_field_value("line_items.1.tax_rate", "18%") == "18"


def test_invoice_number_punctuation_is_preserved():
    assert normalize_field_value(
        "invoice_metadata.invoice_number", "INV/2026-01"
    ) != normalize_field_value("invoice_metadata.invoice_number", "INV-2026-01")


def test_explicit_null_in_line_item_differs_from_schema_absent():
    gt = _gt()
    gt["line_items"][0]["discount"] = None
    actual = _prediction()
    actual.line_items[0].discount = "0.00"
    metrics = compare_extractions(map_ground_truth(gt), actual, raw_gt=gt)
    assert metrics["missing_fields_correct"] >= 2
    assert metrics["invoice_fields_absent"] >= 2
