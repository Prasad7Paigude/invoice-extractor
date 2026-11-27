"""Explicit ground-truth → canonical-schema mapping and metric helpers.

Original ground-truth JSON files are never modified. The mapping is a small,
documented adapter used only for evaluation:

- GT ``taxable_value`` / ``tax_rate`` are kept as canonical field names; the
  Phase 0 names ``taxable_amount`` / ``tax_percentage`` are intentionally NOT
  used, because the real dataset uses the former.
- GT ``amount_in_words`` is a language-keyed object; canonical evaluation
  flattens it to ``totals.amount_in_words.<lang>``.
- GT ``reverse_charge`` is multilingual text; the original is preserved and a
  conservative normalized boolean is derived (unknown text stays ``None``).
- PO fields, bank fields and signatory notes map one-to-one.
- All numeric GT values become exact decimal strings via Pydantic validators.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from app.schemas.extraction import (
    InvoiceExtraction,
    InvoiceExtractionCore,
    normalize_reverse_charge,
)

_MONEY_FIELDS = {
    "rate", "discount", "taxable_value", "tax_rate",
    "cgst_rate", "cgst_amount", "sgst_rate", "sgst_amount",
    "igst_rate", "igst_amount", "cess_rate", "cess_amount", "total_amount",
    "cgst_total", "sgst_total", "igst_total", "cess_total", "total_tax",
    "subtotal", "total_taxable_value", "other_charges", "pre_rounding_total",
    "round_off", "grand_total",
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


def _equal(field: str, expected: Any, actual: Any) -> bool:
    if expected is None:
        return actual is None or actual == ""
    if actual is None:
        return False
    if field in _MONEY_FIELDS:
        left, right = _decimal(expected), _decimal(actual)
        return left is not None and right is not None and left == right
    return str(expected).strip() == str(actual).strip()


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


def compare_extractions(
    expected: InvoiceExtraction, actual: InvoiceExtraction
) -> dict[str, Any]:
    """Compare one prediction with one mapped ground-truth record.

    Denominators are explicit: only fields that are non-null in ground truth are
    counted as expected-present, and null fields are scored separately as
    missing-field detection.
    """
    exp_flat = flatten_fields(expected)
    act_flat = flatten_fields(actual)

    present = [key for key, value in exp_flat.items() if value is not None]
    absent = [key for key, value in exp_flat.items() if value is None]
    present_hits = sum(
        1 for key in present if _equal(key.split(".")[-1], exp_flat[key], act_flat.get(key))
    )
    absent_hits = sum(1 for key in absent if act_flat.get(key) is None)

    # Line items: match by sr_no when available, otherwise by position.
    exp_items = expected.line_items
    act_items = actual.line_items
    act_by_sr = {item.sr_no: item for item in act_items if item.sr_no is not None}
    row_hits = 0
    field_hits = 0
    field_total = 0
    money_hits = 0
    money_total = 0
    for index, exp_item in enumerate(exp_items):
        act_item = act_by_sr.get(exp_item.sr_no)
        if act_item is None and index < len(act_items) and exp_item.sr_no is None:
            act_item = act_items[index]
        if act_item is None:
            field_total += 1
            continue
        exp_row = exp_item.model_dump(exclude_none=True)
        act_row = act_item.model_dump()
        row_ok = True
        for field, value in exp_row.items():
            if field == "sr_no":
                continue
            field_total += 1
            ok = _equal(field, value, act_row.get(field))
            field_hits += int(ok)
            row_ok &= ok
            if field in _MONEY_FIELDS:
                money_total += 1
                money_hits += int(ok)
        row_hits += int(row_ok)

    return {
        "invoice_fields_present": len(present),
        "invoice_fields_present_exact": present_hits,
        "invoice_fields_absent": len(absent),
        "missing_fields_correct": absent_hits,
        "line_items_expected": len(exp_items),
        "line_items_predicted": len(act_items),
        "line_items_row_exact": row_hits,
        "line_item_fields_total": field_total,
        "line_item_fields_exact": field_hits,
        "monetary_fields_total": money_total,
        "monetary_fields_exact": money_hits,
    }
