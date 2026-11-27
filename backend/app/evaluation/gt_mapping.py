"""Ground-truth → canonical-schema mapping and trustworthy comparison metrics.

Original ground-truth JSON files are never modified. This module is the
documented evaluation adapter:

- GT ``taxable_value`` / ``tax_rate`` are canonical field names; Phase 0 names
  ``taxable_amount`` / ``tax_percentage`` are intentionally not used.
- ``amount_in_words`` is a language-keyed object, flattened to
  ``totals.amount_in_words.<lang>``.
- ``reverse_charge`` multilingual text is preserved with a conservative derived
  boolean.
- Numeric GT values become exact decimal strings through Pydantic validators.

Evaluator v2 adds three annotation states read from the **raw** GT JSON:
``present``, ``explicit_null``, and ``schema_absent``. Schema-absent fields are
excluded from denominators. Raw exact and field-specific normalized exact
metrics are reported separately; normalization never replaces the raw metric.
"""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation
from typing import Any

from app.schemas.extraction import (
    InvoiceExtraction,
    InvoiceExtractionCore,
    normalize_reverse_charge,
)

EVALUATOR_VERSION = "evaluator-v2"

_MONEY_FIELDS = {
    "rate", "discount", "taxable_value", "tax_rate", "cgst_rate", "cgst_amount",
    "sgst_rate", "sgst_amount", "igst_rate", "igst_amount", "cess_rate",
    "cess_amount", "total_amount", "cgst_total", "sgst_total", "igst_total",
    "cess_total", "total_tax", "subtotal", "total_taxable_value",
    "other_charges", "pre_rounding_total", "round_off", "grand_total",
}
_FREE_TEXT_FIELDS = {
    "description", "name", "address", "billing_address", "shipping_address",
    "bank_name", "payment_terms", "notes", "authorized_signatory",
}


def map_ground_truth(gt: dict[str, Any]) -> InvoiceExtraction:
    """Convert one original ground-truth record into the canonical model."""
    core = InvoiceExtractionCore.model_validate(
        {
            "invoice_metadata": gt.get("invoice_metadata", {}),
            "seller": gt.get("seller", {}),
            "buyer": gt.get("buyer", {}),
            "line_items": gt.get("line_items", []),
            "tax_details": gt.get("tax_details", {}),
            "totals": gt.get("totals", {}),
            "additional_information": gt.get("additional_information", {}),
        }
    )
    result = InvoiceExtraction.model_validate(core.model_dump())
    result.reverse_charge_normalized = normalize_reverse_charge(
        result.invoice_metadata.reverse_charge
    )
    return result


def _decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value).replace(",", "").rstrip("%").strip())
    except (InvalidOperation, ValueError):
        return None


def _equal_raw(field: str, expected: Any, actual: Any) -> bool:
    if expected is None:
        return actual is None or actual == ""
    if actual is None:
        return False
    if field in _MONEY_FIELDS:
        left, right = _decimal(expected), _decimal(actual)
        return left is not None and right is not None and left == right
    return str(expected).strip() == str(actual).strip()


# Backwards-compatible alias used by existing tests and scripts.
def _equal(field: str, expected: Any, actual: Any) -> bool:
    return _equal_raw(field, expected, actual)


def normalize_field_value(path: str, value: Any) -> Any:
    """Field-specific normalization. Identifiers keep their internal characters."""
    if value is None:
        return None
    field = path.rsplit(".", 1)[-1]
    if field in _MONEY_FIELDS:
        number = _decimal(value)
        return format(number, "f") if number is not None else str(value).strip()
    if field in _FREE_TEXT_FIELDS or path.startswith("totals.amount_in_words."):
        text = unicodedata.normalize("NFKC", str(value))
        text = text.replace("\u200d", "").replace("\u200c", "")
        return re.sub(r"\s+", " ", text).strip()
    # GSTIN, PAN, invoice numbers, HSN/SAC, IFSC and other identifiers:
    # trim only the edges; never substitute or remove meaningful characters.
    return str(value).strip()


def _equal_normalized(path: str, expected: Any, actual: Any) -> bool:
    field = path.rsplit(".", 1)[-1]
    return _equal_raw(field, normalize_field_value(path, expected),
                      normalize_field_value(path, actual))


def annotation_states(raw_gt: dict[str, Any]) -> dict[str, str]:
    """Read raw GT keys to classify each field as present / explicit_null."""
    states: dict[str, str] = {}
    for section in (
        "invoice_metadata", "seller", "buyer", "tax_details", "totals",
        "additional_information",
    ):
        obj = raw_gt.get(section)
        if not isinstance(obj, dict):
            continue
        for key, value in obj.items():
            path = f"{section}.{key}"
            if isinstance(value, dict):
                for language, text in value.items():
                    lang_path = f"{path}.{language}"
                    states[lang_path] = "explicit_null" if text is None else "present"
            else:
                states[path] = "explicit_null" if value is None else "present"

    for index, item in enumerate(raw_gt.get("line_items", [])):
        if not isinstance(item, dict):
            continue
        serial = item.get("sr_no")
        key = serial if serial is not None else index + 1
        for field, value in item.items():
            if field == "sr_no":
                continue
            path = f"line_items.{key}.{field}"
            states[path] = "explicit_null" if value is None else "present"
    return states


def flatten_fields(extraction: InvoiceExtraction) -> dict[str, Any]:
    """Flatten scalar fields for field-level comparison."""
    data = extraction.model_dump(exclude={"reverse_charge_normalized", "line_items"})
    flat: dict[str, Any] = {}
    for section, values in data.items():
        if not isinstance(values, dict):
            continue
        for key, value in values.items():
            if section == "totals" and key == "amount_in_words" and isinstance(value, dict):
                for language, text in value.items():
                    flat[f"totals.amount_in_words.{language}"] = text
            else:
                flat[f"{section}.{key}"] = value
    return flat


def _predicted_line_items(actual: InvoiceExtraction) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for index, item in enumerate(actual.line_items):
        key = item.sr_no if item.sr_no is not None else index + 1
        result[str(key)] = item.model_dump()
    return result


def compare_extractions(
    expected: InvoiceExtraction,
    actual: InvoiceExtraction,
    raw_gt: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare one prediction with one mapped ground-truth record.

    If ``raw_gt`` is supplied, three annotation states are distinguished using
    the original JSON. Without it, the legacy Pydantic-only behaviour is kept
    for backwards compatibility with existing callers.
    """
    exp_flat = flatten_fields(expected)
    act_flat = flatten_fields(actual)
    states = annotation_states(raw_gt) if raw_gt is not None else {
        path: ("explicit_null" if value is None else "present")
        for path, value in exp_flat.items()
    }

    metrics: dict[str, Any] = {
        "evaluator_version": EVALUATOR_VERSION,
        "invoice_fields_present": 0,
        "invoice_fields_present_exact": 0,
        "normalized_invoice_fields_present_exact": 0,
        "invoice_fields_absent": 0,
        "missing_fields_correct": 0,
        "schema_absent_fields": 0,
        "expected_present_null": 0,
        "line_items_expected": len(expected.line_items),
        "line_items_predicted": len(actual.line_items),
        "line_items_row_exact": 0,
        "normalized_line_items_row_exact": 0,
        "line_item_fields_total": 0,
        "line_item_fields_exact": 0,
        "normalized_line_item_fields_exact": 0,
        "monetary_fields_total": 0,
        "monetary_fields_exact": 0,
    }

    # Canonical fields that have no corresponding annotation in raw GT are
    # schema-absent: report them, but exclude them from all denominators.
    for path in set(exp_flat) | set(act_flat):
        if not path.startswith("line_items.") and path not in states:
            metrics["schema_absent_fields"] += 1

    for path, state in states.items():
        if not path.startswith("line_items."):
            if state == "schema_absent":
                metrics["schema_absent_fields"] += 1
                continue
            exp_value = exp_flat.get(path)
            act_value = act_flat.get(path)
            if state == "explicit_null":
                metrics["invoice_fields_absent"] += 1
                if act_value is None or act_value == "":
                    metrics["missing_fields_correct"] += 1
                continue
            metrics["invoice_fields_present"] += 1
            if act_value is None:
                metrics["expected_present_null"] += 1
            if _equal_raw(path.rsplit(".", 1)[-1], exp_value, act_value):
                metrics["invoice_fields_present_exact"] += 1
            if _equal_normalized(path, exp_value, act_value):
                metrics["normalized_invoice_fields_present_exact"] += 1

    predicted_items = _predicted_line_items(actual)
    for item in expected.line_items:
        serial = str(item.sr_no) if item.sr_no is not None else None
        exp_row = item.model_dump()
        act_row: dict[str, Any] | None = None
        if serial is not None and serial in predicted_items:
            act_row = predicted_items[serial]
        elif serial is None:
            # Positional fallback only for unnumbered rows.
            position = expected.line_items.index(item)
            if position < len(actual.line_items):
                act_row = actual.line_items[position].model_dump()
        raw_row_ok = act_row is not None
        normalized_row_ok = act_row is not None
        for field, exp_value in exp_row.items():
            if field == "sr_no":
                continue
            path = f"line_items.{serial or 'positional'}.{field}"
            state = states.get(path, "schema_absent")
            if state == "schema_absent":
                metrics["schema_absent_fields"] += 1
                continue
            actual_value = act_row.get(field) if act_row else None
            if state == "explicit_null":
                if actual_value not in (None, ""):
                    raw_row_ok = False
                    normalized_row_ok = False
                continue
            metrics["line_item_fields_total"] += 1
            raw_hit = _equal_raw(field, exp_value, actual_value)
            normalized_hit = _equal_normalized(path, exp_value, actual_value)
            metrics["line_item_fields_exact"] += int(raw_hit)
            metrics["normalized_line_item_fields_exact"] += int(normalized_hit)
            raw_row_ok &= raw_hit
            normalized_row_ok &= normalized_hit
            if field in _MONEY_FIELDS:
                metrics["monetary_fields_total"] += 1
                metrics["monetary_fields_exact"] += int(raw_hit)
        metrics["line_items_row_exact"] += int(raw_row_ok)
        metrics["normalized_line_items_row_exact"] += int(normalized_row_ok)

    return metrics
