"""Canonical structured invoice schema for Gemini semantic extraction.

Monetary and rate fields are decimal strings, not binary floats. Pydantic
validators normalize commas/percent signs while preserving precision. Missing
values are always ``None``; the model is explicitly instructed never to invent
them. ``InvoiceExtractionCore`` is the schema sent to Gemini;
``InvoiceExtraction`` adds backend-derived fields.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import BaseModel, Field, field_validator


def _normalize_decimal(value: Any, *, percent: bool = False) -> str | None:
    """Convert a model-provided number/string to an exact decimal string."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("boolean is not a valid numeric value")
    if isinstance(value, (int, float, Decimal)):
        value = str(value)
    text = str(value).strip().replace(",", "")
    if percent:
        text = text.rstrip("%").strip()
    if not text:
        return None
    try:
        number = Decimal(text)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"invalid decimal value: {text!r}") from exc
    return format(number, "f")


def _money_validator(cls: Any, value: Any) -> str | None:
    return _normalize_decimal(value)


def _rate_validator(cls: Any, value: Any) -> str | None:
    return _normalize_decimal(value, percent=True)


def _quantity_validator(cls: Any, value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("boolean is not a valid quantity")
    return str(value).strip() or None


class InvoiceMetadata(BaseModel):
    invoice_number: str | None = None
    invoice_date: str | None = None
    due_date: str | None = None
    po_number: str | None = None
    po_date: str | None = None
    invoice_type: str | None = None
    currency: str | None = None
    place_of_supply: str | None = None
    reverse_charge: str | None = None


class Seller(BaseModel):
    name: str | None = None
    address: str | None = None
    gstin: str | None = None
    pan: str | None = None
    state: str | None = None
    state_code: str | None = None
    email: str | None = None
    phone: str | None = None


class Buyer(BaseModel):
    name: str | None = None
    billing_address: str | None = None
    shipping_address: str | None = None
    gstin: str | None = None
    pan: str | None = None
    state: str | None = None
    state_code: str | None = None
    email: str | None = None
    phone: str | None = None


class LineItem(BaseModel):
    sr_no: int | None = None
    description: str | None = None
    hsn_sac: str | None = None
    quantity: str | None = None
    unit: str | None = None
    rate: str | None = None
    discount: str | None = None
    taxable_value: str | None = None
    tax_rate: str | None = None
    cgst_rate: str | None = None
    cgst_amount: str | None = None
    sgst_rate: str | None = None
    sgst_amount: str | None = None
    igst_rate: str | None = None
    igst_amount: str | None = None
    cess_rate: str | None = None
    cess_amount: str | None = None
    total_amount: str | None = None

    _validate_money = field_validator(
        "rate",
        "discount",
        "taxable_value",
        "cgst_amount",
        "sgst_amount",
        "igst_amount",
        "cess_amount",
        "total_amount",
        mode="before",
    )(_money_validator)
    _validate_rates = field_validator(
        "cgst_rate", "sgst_rate", "igst_rate", "cess_rate", mode="before"
    )(_rate_validator)
    _validate_tax_rate = field_validator("tax_rate", mode="before")(_rate_validator)
    _validate_quantity = field_validator("quantity", mode="before")(_quantity_validator)


class TaxDetails(BaseModel):
    tax_mode: str | None = None
    cgst_total: str | None = None
    sgst_total: str | None = None
    igst_total: str | None = None
    cess_total: str | None = None
    total_tax: str | None = None

    _validate_money = field_validator(
        "cgst_total", "sgst_total", "igst_total", "cess_total", "total_tax", mode="before"
    )(_money_validator)


class InvoiceTotals(BaseModel):
    currency: str | None = None
    subtotal: str | None = None
    total_taxable_value: str | None = None
    total_tax: str | None = None
    other_charges: str | None = None
    pre_rounding_total: str | None = None
    round_off: str | None = None
    grand_total: str | None = None
    amount_in_words: dict[str, str] | None = None

    _validate_money = field_validator(
        "subtotal",
        "total_taxable_value",
        "total_tax",
        "other_charges",
        "pre_rounding_total",
        "round_off",
        "grand_total",
        mode="before",
    )(_money_validator)


class AdditionalInformation(BaseModel):
    bank_name: str | None = None
    account_number: str | None = None
    ifsc: str | None = None
    upi_id: str | None = None
    payment_terms: str | None = None
    notes: str | None = None
    authorized_signatory: str | None = None


class InvoiceExtractionCore(BaseModel):
    """Exactly the structure requested from Gemini via structured output."""

    invoice_metadata: InvoiceMetadata = Field(default_factory=InvoiceMetadata)
    seller: Seller = Field(default_factory=Seller)
    buyer: Buyer = Field(default_factory=Buyer)
    line_items: list[LineItem] = Field(default_factory=list)
    tax_details: TaxDetails = Field(default_factory=TaxDetails)
    totals: InvoiceTotals = Field(default_factory=InvoiceTotals)
    additional_information: AdditionalInformation = Field(
        default_factory=AdditionalInformation
    )


def normalize_reverse_charge(text: str | None) -> bool | None:
    """Best-effort normalization; unknown/multilingual text stays ``None``."""
    if text is None:
        return None
    lowered = text.strip().lower()
    if not lowered:
        return None
    negatives = ("no", "नहीं", "नाही", "not applicable", "false", "n/a")
    positives = ("yes", "हाँ", "हां", "true", "applicable")
    if any(token in lowered for token in negatives):
        return False
    if any(token in lowered for token in positives):
        return True
    return None


class InvoiceExtraction(InvoiceExtractionCore):
    """Canonical stored result with backend-derived normalization."""

    reverse_charge_normalized: bool | None = None
