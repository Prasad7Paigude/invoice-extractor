#!/usr/bin/env python3
"""
Deterministic Synthetic Multilingual Indian GST Invoice Dataset v2.0 Generator.
Generates 12 structurally faithful variations (INV-10 .. INV-21) across 4 reference groups:
  - Group A (INV-01 ref): INV-10, INV-11, INV-12 (2p English digital baseline)
  - Group B (INV-09 ref): INV-13, INV-14, INV-15 (2p English digital non-zero round-off)
  - Group C (INV-08 ref): INV-16, INV-17, INV-18 (5p English digital complex multipage w/ landscape + rotated)
  - Group D (INV-07 ref): INV-19, INV-20, INV-21 (5p Multilingual hybrid EN/HI/GU, P3 & P5 scanned 300 DPI)

All entities, GSTINs, PANs, addresses, and bank details are 100% FICTIONAL and SYNTHETIC.
"""

import io
import json
import os
import random
import subprocess
import tempfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pdfplumber
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter
from weasyprint import HTML

random.seed(2026)
np.random.seed(2026)

BASE_DIR = Path(__file__).resolve().parent.parent
INVOICES_DIR = BASE_DIR / "invoices"
GROUND_TRUTH_DIR = BASE_DIR / "ground_truth"
MANIFESTS_DIR = BASE_DIR / "manifests"


# ---------------------------------------------------------------------------
# Decimal Arithmetic & Indian Formatting Helpers
# ---------------------------------------------------------------------------

def d2(val: Any) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def indian_comma(val: Decimal) -> str:
    val = d2(val)
    sign = "-" if val < 0 else ""
    val = abs(val)
    s = f"{val:.2f}"
    whole, dec = s.split(".")
    if len(whole) <= 3:
        return f"{sign}{whole}.{dec}"
    last3 = whole[-3:]
    rest = whole[:-3]
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return f"{sign}{','.join(groups)},{last3}.{dec}"


_EN_ONES = [
    "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
    "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
    "Seventeen", "Eighteen", "Nineteen"
]
_EN_TENS = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def _en_below_100(n: int) -> str:
    if n < 20:
        return _EN_ONES[n]
    return (_EN_TENS[n // 10] + (" " + _EN_ONES[n % 10] if n % 10 else "")).strip()


def _en_below_1000(n: int) -> str:
    if n < 100:
        return _en_below_100(n)
    rem = n % 100
    return _EN_ONES[n // 100] + " Hundred" + (" " + _en_below_100(rem) if rem else "")


def num_to_words_en(amount: Decimal) -> str:
    amount = d2(amount)
    whole = int(amount)
    paise = int((amount - whole) * 100)
    if whole == 0:
        words = "Zero"
    else:
        parts = []
        crore = whole // 10000000
        whole %= 10000000
        lakh = whole // 100000
        whole %= 100000
        thousand = whole // 1000
        rest = whole % 1000
        if crore:
            parts.append(f"{_en_below_1000(crore)} Crore")
        if lakh:
            parts.append(f"{_en_below_1000(lakh)} Lakh")
        if thousand:
            parts.append(f"{_en_below_1000(thousand)} Thousand")
        if rest:
            parts.append(_en_below_1000(rest))
        words = " ".join(parts)
    if paise:
        return f"Rupees {words} and {_en_below_100(paise)} Paise Only"
    return f"Rupees {words} Only"


_HI_0_99 = [
    "शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ",
    "दस", "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह", "अठारह", "उन्नीस",
    "बीस", "इक्कीस", "बाईस", "तेईस", "चौबीस", "पच्चीस", "छब्बीस", "सत्ताईस", "अट्ठाईस", "उनतीस",
    "तीस", "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस",
    "चालीस", "इकतालीस", "बयालीस", "तैंतालीस", "चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास",
    "पचास", "इक्यावन", "बावन", "तिरपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ",
    "साठ", "इकसठ", "बासठ", "तिरसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ", "उनहत्तर",
    "सत्तर", "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छहत्तर", "सतहत्तर", "अठहत्तर", "उनासी",
    "अस्सी", "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी", "नवासी",
    "नब्बे", "इक्यानवे", "बानवे", "तिरानवे", "चौरानवे", "पचानवे", "छियानवे", "सत्तानवे", "अट्ठानवे", "निन्यानवे"
]


def _hi_below_1000(n: int) -> str:
    if n < 100:
        return _HI_0_99[n] if n > 0 else ""
    rem = n % 100
    return f"{_HI_0_99[n // 100]} सौ" + (f" {_HI_0_99[rem]}" if rem else "")


def num_to_words_hi(amount: Decimal) -> str:
    amount = d2(amount)
    whole = int(amount)
    paise = int((amount - whole) * 100)
    if whole == 0:
        words = "शून्य"
    else:
        parts = []
        crore = whole // 10000000
        whole %= 10000000
        lakh = whole // 100000
        whole %= 100000
        thousand = whole // 1000
        rest = whole % 1000
        if crore:
            parts.append(f"{_hi_below_1000(crore)} करोड़")
        if lakh:
            parts.append(f"{_HI_0_99[lakh]} लाख")
        if thousand:
            parts.append(f"{_HI_0_99[thousand]} हज़ार")
        if rest:
            parts.append(_hi_below_1000(rest))
        words = " ".join(parts)
    if paise:
        return f"रुपये {words} और {_HI_0_99[paise]} पैसे मात्र"
    return f"रुपये {words} मात्र"


def compute_invoice_financials(spec: Dict[str, Any]) -> Dict[str, Any]:
    inter_state = spec["tax_mode"] == "IGST"
    computed_items = []
    subtotal = Decimal("0.00")
    total_taxable = Decimal("0.00")
    cgst_total = Decimal("0.00")
    sgst_total = Decimal("0.00")
    igst_total = Decimal("0.00")

    for idx, item in enumerate(spec["raw_items"], start=1):
        qty = Decimal(str(item["quantity"]))
        rate = d2(item["rate"])
        discount = d2(item.get("discount", "0.00"))
        gross = d2(qty * rate)
        taxable = d2(gross - discount)
        tax_rate = Decimal(str(item["tax_rate"]))

        if inter_state:
            cgst = Decimal("0.00")
            sgst = Decimal("0.00")
            igst = d2(taxable * tax_rate / Decimal("100"))
        else:
            half = tax_rate / Decimal("2")
            cgst = d2(taxable * half / Decimal("100"))
            sgst = d2(taxable * half / Decimal("100"))
            igst = Decimal("0.00")

        line_total = d2(taxable + cgst + sgst + igst)
        subtotal += gross
        total_taxable += taxable
        cgst_total += cgst
        sgst_total += sgst
        igst_total += igst

        computed_items.append({
            "sr_no": idx,
            "description": item["description"],
            "hsn_sac": item["hsn_sac"],
            "quantity": float(qty) if qty != int(qty) else int(qty),
            "unit": item["unit"],
            "rate": float(rate),
            "discount": float(discount),
            "taxable_value": float(taxable),
            "tax_rate": float(tax_rate),
            "cgst": float(cgst) if not inter_state else None,
            "sgst": float(sgst) if not inter_state else None,
            "igst": float(igst) if inter_state else None,
            "cess": None,
            "total_amount": float(line_total),
        })

    other_charges = d2(spec.get("other_charges", "0.00"))
    pre_round = d2(total_taxable + cgst_total + sgst_total + igst_total + other_charges)
    if spec.get("apply_round_off", True):
        grand_total = pre_round.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        round_off = d2(grand_total - pre_round)
    else:
        grand_total = pre_round
        round_off = Decimal("0.00")

    words_lang = spec.get("amount_words_languages", ["en"])
    amount_words = {}
    if "en" in words_lang:
        amount_words["en"] = num_to_words_en(grand_total)
    if "hi" in words_lang:
        amount_words["hi"] = num_to_words_hi(grand_total)

    return {
        "line_items": computed_items,
        "tax_details": {
            "tax_mode": spec["tax_mode"],
            "cgst_total": float(d2(cgst_total)) if not inter_state else None,
            "sgst_total": float(d2(sgst_total)) if not inter_state else None,
            "igst_total": float(d2(igst_total)) if inter_state else None,
            "cess_total": None,
            "total_tax": float(d2(cgst_total + sgst_total + igst_total)),
        },
        "totals": {
            "currency": "INR",
            "subtotal": float(d2(subtotal)),
            "total_taxable_value": float(d2(total_taxable)),
            "other_charges": float(other_charges) if other_charges > 0 else None,
            "pre_rounding_total": float(pre_round),
            "round_off": float(round_off),
            "grand_total": float(d2(grand_total)),
            "amount_in_words": amount_words,
        },
    }


# ---------------------------------------------------------------------------
# 12 New Fictional Invoice Specifications (INV-10 .. INV-21)
# ---------------------------------------------------------------------------

def get_v2_specs() -> List[Dict[str, Any]]:
    return [
        # ---------------- GROUP A (Reference: INV-01) ----------------
        {
            "document_id": "INV-10", "reference_id": "INV-01", "group": "A",
            "filename": "INV-10_english_digital.pdf",
            "language": ["English"], "document_type": "digital", "expected_pages": 2,
            "tax_mode": "CGST_SGST", "apply_round_off": True, "other_charges": "0.00",
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "CHN/2026-27/1010", "invoice_date": "02/10/2026", "due_date": "01/11/2026",
                "po_number": "PO-TN-2026-1044", "po_date": None, "currency": "INR",
                "invoice_type": "Tax Invoice", "place_of_supply": "Tamil Nadu (33)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Coromandel Industrial Bearings Pvt. Ltd. (Fictional)",
                "address": "Plot B-22, Ambattur Industrial Estate\nChennai, Tamil Nadu - 600058",
                "gstin": "33AAAFC1010A1Z2", "pan": "AAAFC1010A", "state": "Tamil Nadu", "state_code": "33",
                "email": "billing@coromandel-fictional.example.in", "phone": "+91-90000-01001",
            },
            "buyer": {
                "name": "Kongu Textile Machinery Works Ltd. (Fictional)",
                "billing_address": "14, Avinashi Road, Peelamedu\nCoimbatore, Tamil Nadu - 641004",
                "shipping_address": "Unit 3, SIDCO Industrial Park, Kurichi\nCoimbatore, Tamil Nadu - 641021",
                "gstin": "33AABFK1010B1Z9", "pan": "AABFK1010B", "state": "Tamil Nadu", "state_code": "33",
                "email": "ap@kongu-machinery.example.com", "phone": "+91-90000-01002",
            },
            "raw_items": [
                {"description": "Deep Groove Ball Bearing 6208-2RS Sealed", "hsn_sac": "84821011", "quantity": 50, "unit": "PCS", "rate": "420.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Tapered Roller Bearing Set 30206 Heavy Duty", "hsn_sac": "84822011", "quantity": 30, "unit": "SET", "rate": "890.00", "discount": "300.00", "tax_rate": 18},
                {"description": "Cast Iron Pillow Block Housing UCP-208", "hsn_sac": "84833000", "quantity": 20, "unit": "NOS", "rate": "1150.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Synthetic High-Temp Bearing Grease (5 Kg Pail)", "hsn_sac": "27101980", "quantity": 10, "unit": "PAIL", "rate": "1650.00", "discount": "500.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Coromandel Test Bank", "account_number": "0001000100001010",
                "ifsc": "EXMP0001010", "upi_id": "coromandel.test@exampleupi",
                "payment_terms": "Net 30 days from invoice date.",
                "notes": "Synthetic v2.0 variation of INV-01 (English digital baseline, Tamil Nadu intra-state).",
                "authorized_signatory": "Authorized Signatory - Coromandel Bearings (Fictional)",
            },
            "expected_edge_cases": ["Separate billing and shipping addresses", "Line-item discounts", "Indian comma-formatted currency values"],
            "validation_notes": ["Group A variation 1/3 modeled on INV-01."],
        },
        {
            "document_id": "INV-11", "reference_id": "INV-01", "group": "A",
            "filename": "INV-11_english_digital.pdf",
            "language": ["English"], "document_type": "digital", "expected_pages": 2,
            "tax_mode": "IGST", "apply_round_off": True, "other_charges": "0.00",
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "HYD/2026-27/1105", "invoice_date": "05/10/2026", "due_date": "04/11/2026",
                "po_number": "PO-AP-2026-1109", "po_date": None, "currency": "INR",
                "invoice_type": "Tax Invoice", "place_of_supply": "Andhra Pradesh (37)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Golconda Lab Instruments Pvt. Ltd. (Fictional)",
                "address": "Plot 49, IDA Jeedimetla Phase III\nHyderabad, Telangana - 500055",
                "gstin": "36AAAFG1105C1Z4", "pan": "AAAFG1105C", "state": "Telangana", "state_code": "36",
                "email": "invoices@golconda-fictional.example.com", "phone": "+91-90000-01101",
            },
            "buyer": {
                "name": "Visakha Marine Diagnostics Ltd. (Fictional)",
                "billing_address": "Door 18-4-22, Dwaraka Nagar\nVisakhapatnam, Andhra Pradesh - 530016",
                "shipping_address": "Port Logistics Yard 2, Gajuwaka\nVisakhapatnam, Andhra Pradesh - 530026",
                "gstin": "37AABFV1105D1Z7", "pan": "AABFV1105D", "state": "Andhra Pradesh", "state_code": "37",
                "email": "finance@visakha-diag.example.in", "phone": "+91-90000-01102",
            },
            "raw_items": [
                {"description": "Benchtop pH & Conductivity Meter Digital", "hsn_sac": "90278990", "quantity": 6, "unit": "NOS", "rate": "7800.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Borosilicate Volumetric Flask Set 500ml (Pack of 12)", "hsn_sac": "70179010", "quantity": 12, "unit": "PCK", "rate": "2100.00", "discount": "200.00", "tax_rate": 18},
                {"description": "Magnetic Stirrer with Ceramic Hot Plate 5L", "hsn_sac": "84198990", "quantity": 4, "unit": "NOS", "rate": "9450.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Optical Dissolved Oxygen Probe Replacement Sensor", "hsn_sac": "90279090", "quantity": 8, "unit": "PCS", "rate": "3600.00", "discount": "400.00", "tax_rate": 18},
                {"description": "Deionized Water Cartridge Filter Pack", "hsn_sac": "84212190", "quantity": 10, "unit": "PCK", "rate": "1250.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Deccan Test Bank", "account_number": "0001100110001105",
                "ifsc": "EXMP0001105", "upi_id": "golconda.test@exampleupi",
                "payment_terms": "Net 30 days via NEFT/RTGS.",
                "notes": "Synthetic v2.0 variation of INV-01 (inter-state Telangana 36 -> Andhra Pradesh 37 IGST).",
                "authorized_signatory": "Authorized Signatory - Golconda Lab (Fictional)",
            },
            "expected_edge_cases": ["Inter-state IGST supply", "Separate billing and shipping addresses", "5 line items"],
            "validation_notes": ["Group A variation 2/3 modeled on INV-01 with IGST."],
        },
        {
            "document_id": "INV-12", "reference_id": "INV-01", "group": "A",
            "filename": "INV-12_english_digital.pdf",
            "language": ["English"], "document_type": "digital", "expected_pages": 2,
            "tax_mode": "CGST_SGST", "apply_round_off": True, "other_charges": "0.00",
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "GGN/2026-27/1208", "invoice_date": "08/10/2026", "due_date": "07/11/2026",
                "po_number": "PO-HR-2026-1208", "po_date": None, "currency": "INR",
                "invoice_type": "Tax Invoice", "place_of_supply": "Haryana (06)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Aravalli Sheet Metal Fabricators Pvt. Ltd. (Fictional)",
                "address": "Plot 112, IMT Manesar Sector 6\nGurugram, Haryana - 122050",
                "gstin": "06AAAFA1208E1Z1", "pan": "AAAFA1208E", "state": "Haryana", "state_code": "06",
                "email": "sales@aravalli-fictional.example.in", "phone": "+91-90000-01201",
            },
            "buyer": {
                "name": "Panipat Cold Chain Equipment Co. (Fictional)",
                "billing_address": "Plot 27, HUDA Industrial Sector 29\nPanipat, Haryana - 132103",
                "shipping_address": "Cold Storage Bay 5, NH-44 Bypass\nPanipat, Haryana - 132104",
                "gstin": "06AABFP1208F1Z6", "pan": "AABFP1208F", "state": "Haryana", "state_code": "06",
                "email": "accounts@panipat-cold.example.com", "phone": "+91-90000-01202",
            },
            "raw_items": [
                {"description": "Powder Coated Steel Control Panel Enclosure 600x400mm", "hsn_sac": "85381010", "quantity": 18, "unit": "NOS", "rate": "2450.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Galvanized Perforated Cable Tray 150mm (2.5m Length)", "hsn_sac": "73089090", "quantity": 65, "unit": "PCS", "rate": "540.00", "discount": "500.00", "tax_rate": 18},
                {"description": "Insulated PUF Wall Panel Cam-Lock Fastener Set", "hsn_sac": "73181500", "quantity": 100, "unit": "SET", "rate": "195.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Northern Test Bank", "account_number": "0001200120001208",
                "ifsc": "EXMP0001208", "upi_id": "aravalli.test@exampleupi",
                "payment_terms": "Net 30 days from invoice date.",
                "notes": "Synthetic v2.0 variation of INV-01 (Haryana intra-state CGST + SGST).",
                "authorized_signatory": "Authorized Signatory - Aravalli Metal (Fictional)",
            },
            "expected_edge_cases": ["Separate billing and shipping addresses", "3 line items", "Intra-state CGST+SGST"],
            "validation_notes": ["Group A variation 3/3 modeled on INV-01."],
        },

        # ---------------- GROUP B (Reference: INV-09 Non-Zero Round-Off) ----------------
        {
            "document_id": "INV-13", "reference_id": "INV-09", "group": "B",
            "filename": "INV-13_rounding_test.pdf",
            "language": ["English"], "document_type": "digital", "expected_pages": 2,
            "tax_mode": "CGST_SGST", "apply_round_off": True, "other_charges": "150.00",
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "JPR/2026-27/1301", "invoice_date": "11/10/2026", "due_date": "10/11/2026",
                "po_number": "PO-RJ-2026-1301", "po_date": "06/10/2026", "currency": "INR",
                "invoice_type": "Tax Invoice", "place_of_supply": "Rajasthan (08)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Mewar Stone & Ceramic Polishers Pvt. Ltd. (Fictional)",
                "address": "Plot G-31, RIICO Industrial Area Sitapura\nJaipur, Rajasthan - 302022",
                "gstin": "08AAAFM1301G1Z5", "pan": "AAAFM1301G", "state": "Rajasthan", "state_code": "08",
                "email": "billing@mewar-fictional.example.in", "phone": "+91-90000-01301",
            },
            "buyer": {
                "name": "Marwar Architectural Surfaces LLP (Fictional)",
                "billing_address": "19, Basni Phase II Industrial Area\nJodhpur, Rajasthan - 342005",
                "shipping_address": "19, Basni Phase II Industrial Area\nJodhpur, Rajasthan - 342005",
                "gstin": "08AABFM1301H1Z3", "pan": "AABFM1301H", "state": "Rajasthan", "state_code": "08",
                "email": "accounts@marwar-surfaces.example.com", "phone": "+91-90000-01302",
            },
            "raw_items": [
                {"description": "Diamond Abrasive Grinding Pad 100mm (Grit 400)", "hsn_sac": "68042290", "quantity": 11, "unit": "NOS", "rate": "312.45", "discount": "0.00", "tax_rate": 18},
                {"description": "Epoxy Stone Sealer Compound (1 Litre Tin)", "hsn_sac": "32149090", "quantity": 6, "unit": "TIN", "rate": "645.30", "discount": "25.00", "tax_rate": 18},
                {"description": "Microfiber Buffing Bonnet 7-Inch", "hsn_sac": "63071090", "quantity": 9, "unit": "PCS", "rate": "142.15", "discount": "0.00", "tax_rate": 5},
            ],
            "additional_information": {
                "bank_name": "Example Rajputana Test Bank", "account_number": "0001300130001301",
                "ifsc": "EXMP0001301", "upi_id": "mewar.test@exampleupi",
                "payment_terms": "Net 30 days from invoice date.",
                "notes": "Synthetic v2.0 variation of INV-09 testing positive round-off adjustment with other charges.",
                "authorized_signatory": "Authorized Signatory - Mewar Polishers (Fictional)",
            },
            "expected_edge_cases": ["Non-zero positive round-off", "Pre-rounding total displayed", "Other charges included"],
            "validation_notes": ["Group B variation 1/3 modeled on INV-09."],
        },
        {
            "document_id": "INV-14", "reference_id": "INV-09", "group": "B",
            "filename": "INV-14_rounding_test.pdf",
            "language": ["English"], "document_type": "digital", "expected_pages": 2,
            "tax_mode": "CGST_SGST", "apply_round_off": True, "other_charges": "0.00",
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "KOC/2026-27/1402", "invoice_date": "14/10/2026", "due_date": "13/11/2026",
                "po_number": "PO-KL-2026-1402", "po_date": "09/10/2026", "currency": "INR",
                "invoice_type": "Tax Invoice", "place_of_supply": "Kerala (32)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Malabar Spice & Essential Oil Extracts Pvt. Ltd. (Fictional)",
                "address": "Plot 8, KINFRA Food Processing Park, Kakkanad\nKochi, Kerala - 682030",
                "gstin": "32AAAFM1402J1Z8", "pan": "AAAFM1402J", "state": "Kerala", "state_code": "32",
                "email": "orders@malabar-fictional.example.com", "phone": "+91-90000-01401",
            },
            "buyer": {
                "name": "Travancore Culinary Formulations Ltd. (Fictional)",
                "billing_address": "24/118, Technopark Phase I Road\nThiruvananthapuram, Kerala - 695581",
                "shipping_address": "24/118, Technopark Phase I Road\nThiruvananthapuram, Kerala - 695581",
                "gstin": "32AABFT1402K1Z6", "pan": "AABFT1402K", "state": "Kerala", "state_code": "32",
                "email": "ap@travancore-foods.example.in", "phone": "+91-90000-01402",
            },
            "raw_items": [
                {"description": "Cold-Pressed Cardamom Oleoresin (500ml Amber Bottle)", "hsn_sac": "33019029", "quantity": 3, "unit": "BTL", "rate": "1211.15", "discount": "0.00", "tax_rate": 18},
                {"description": "Food-Grade Aluminium Aroma Flask 1L", "hsn_sac": "76129090", "quantity": 7, "unit": "NOS", "rate": "333.25", "discount": "10.00", "tax_rate": 12},
                {"description": "Tamper-Evident Dropper Cap Assembly (Pack of 50)", "hsn_sac": "39235010", "quantity": 4, "unit": "PCK", "rate": "214.60", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Malabar Test Bank", "account_number": "0001400140001402",
                "ifsc": "EXMP0001402", "upi_id": "malabar.test@exampleupi",
                "payment_terms": "Net 30 days from invoice date.",
                "notes": "Synthetic v2.0 variation of INV-09 testing negative round-off adjustment.",
                "authorized_signatory": "Authorized Signatory - Malabar Extracts (Fictional)",
            },
            "expected_edge_cases": ["Non-zero negative round-off", "Pre-rounding total displayed", "Decimal unit rates"],
            "validation_notes": ["Group B variation 2/3 modeled on INV-09 (negative round-off)."],
        },
        {
            "document_id": "INV-15", "reference_id": "INV-09", "group": "B",
            "filename": "INV-15_rounding_test.pdf",
            "language": ["English"], "document_type": "digital", "expected_pages": 2,
            "tax_mode": "IGST", "apply_round_off": True, "other_charges": "275.50",
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "CCU/2026-27/1503", "invoice_date": "16/10/2026", "due_date": "15/11/2026",
                "po_number": "PO-OD-2026-1503", "po_date": "11/10/2026", "currency": "INR",
                "invoice_type": "Tax Invoice", "place_of_supply": "Odisha (21)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Hooghly Tea & Packaging Supplies Pvt. Ltd. (Fictional)",
                "address": "18, Taratala Road Industrial Complex\nKolkata, West Bengal - 700088",
                "gstin": "19AAAFH1503L1Z2", "pan": "AAAFH1503L", "state": "West Bengal", "state_code": "19",
                "email": "billing@hooghly-fictional.example.in", "phone": "+91-90000-01501",
            },
            "buyer": {
                "name": "Kalinga Retail Distributors LLP (Fictional)",
                "billing_address": "Plot 56, Rasulgarh Industrial Estate\nBhubaneswar, Odisha - 751010",
                "shipping_address": "Plot 56, Rasulgarh Industrial Estate\nBhubaneswar, Odisha - 751010",
                "gstin": "21AABFK1503M1Z9", "pan": "AABFK1503M", "state": "Odisha", "state_code": "21",
                "email": "accounts@kalinga-retail.example.com", "phone": "+91-90000-01502",
            },
            "raw_items": [
                {"description": "Foil-Lined Tea Chest Carton 500g", "hsn_sac": "48192090", "quantity": 13, "unit": "BDL", "rate": "418.75", "discount": "0.00", "tax_rate": 12},
                {"description": "Heat-Seal Filter Paper Roll (125mm Width)", "hsn_sac": "48054000", "quantity": 5, "unit": "ROL", "rate": "912.40", "discount": "50.00", "tax_rate": 12},
                {"description": "Stainless Steel Tea Tasting Spoon Set", "hsn_sac": "73239390", "quantity": 9, "unit": "SET", "rate": "244.15", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Eastern Test Bank", "account_number": "0001500150001503",
                "ifsc": "EXMP0001503", "upi_id": "hooghly.test@exampleupi",
                "payment_terms": "Net 30 days from invoice date.",
                "notes": "Synthetic v2.0 variation of INV-09 testing inter-state IGST with non-zero round-off and decimal other charges.",
                "authorized_signatory": "Authorized Signatory - Hooghly Supplies (Fictional)",
            },
            "expected_edge_cases": ["Inter-state IGST", "Non-zero round-off", "Decimal other charges (275.50)"],
            "validation_notes": ["Group B variation 3/3 modeled on INV-09 with IGST."],
        },

        # ---------------- GROUP C (Reference: INV-08 Complex 5-Page) ----------------
        {
            "document_id": "INV-16", "reference_id": "INV-08", "group": "C",
            "filename": "INV-16_complex_multipage.pdf",
            "language": ["English"], "document_type": "digital", "expected_pages": 5,
            "tax_mode": "CGST_SGST", "apply_round_off": True, "other_charges": "18.00",
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "PNQ/2026-27/1601", "invoice_date": "2026-10-19", "due_date": "18-Nov-2026",
                "po_number": "PO-2026-10-19-1601", "po_date": "19/10/2026", "currency": "INR",
                "invoice_type": "Tax Invoice (Consolidated Multi-Rate)", "place_of_supply": "Maharashtra (27)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Godavari Heavy Engineering & Automated Conveyor Systems Private Limited (Fictional)",
                "address": "Block C, 9th Floor, Magarpatta Industrial Towers\nHadapsar, Pune, Maharashtra - 411028",
                "gstin": "27AAAFG1601N1Z4", "pan": "AAAFG1601N", "state": "Maharashtra", "state_code": "27",
                "email": "enterprise@godavari-fictional.example.com", "phone": "+91-90000-01601",
            },
            "buyer": {
                "name": "Sahyadri Automotive Assembly & Logistics Consortium Limited (Fictional)",
                "billing_address": "Plot 88, Ambad MIDC Industrial Area\nNashik, Maharashtra - 422010",
                "shipping_address": "Gate 4, Satpur Assembly Plant\nNashik, Maharashtra - 422007",
                "gstin": "27AABFS1601P1Z2", "pan": "AABFS1601P", "state": "Maharashtra", "state_code": "27",
                "email": "ap@sahyadri-auto.example.in", "phone": "+91-90000-01602",
            },
            "raw_items": [
                {"description": "Modular Belt Conveyor Drive Unit 2.2 kW\nWith VFD speed controller & emergency stop", "hsn_sac": "84283300", "quantity": 27, "unit": "NOS", "rate": "12400.00", "discount": "1400.00", "tax_rate": 18},
                {"description": "Heavy Duty Polycarbonate Safety Guard Panel\nLaser-cut aluminum frame mounting", "hsn_sac": "39206190", "quantity": 18, "unit": "PCS", "rate": "4100.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Photoelectric Retro-Reflective Sensor IP67\n24V DC PNP output with bracket", "hsn_sac": "85365090", "quantity": 24, "unit": "NOS", "rate": "1950.00", "discount": "300.00", "tax_rate": 18},
                {"description": "Thermal Transfer Asset Tag Labels 50x25mm (Roll of 2000)", "hsn_sac": "48211020", "quantity": 30, "unit": "ROLL", "rate": "520.00", "discount": "0.00", "tax_rate": 12},
                {"description": "Armoured 4-Core Control Cable 1.5 sqmm (100m Drum)", "hsn_sac": "85444999", "quantity": 12, "unit": "DRUM", "rate": "6800.00", "discount": "600.00", "tax_rate": 18},
                {"description": "Industrial Control Cabinet 1200x800x400mm\nDual fan ventilation & gland plate", "hsn_sac": "85371000", "quantity": 3, "unit": "NOS", "rate": "29500.00", "discount": "1500.00", "tax_rate": 18},
                {"description": "Servo Drive Amplifier 5 kVA Three-Phase", "hsn_sac": "85044090", "quantity": 2, "unit": "SET", "rate": "68000.00", "discount": "2000.00", "tax_rate": 28},
                {"description": "Nitrile Cut-Resistant Assembly Gloves (Pair)", "hsn_sac": "61161000", "quantity": 80, "unit": "PAIR", "rate": "185.00", "discount": "0.00", "tax_rate": 5},
                {"description": "Anti-Fatigue Interlocking Floor Mat 1m x 1m", "hsn_sac": "40169100", "quantity": 35, "unit": "PCS", "rate": "740.00", "discount": "0.00", "tax_rate": 5},
                {"description": "Quarterly Conveyor Alignment & Tensioning Service\nOn-site engineering visit", "hsn_sac": "998719", "quantity": 1, "unit": "YEAR", "rate": "42000.00", "discount": "0.00", "tax_rate": 18},
                {"description": "SCADA Conveyor Monitoring Module License", "hsn_sac": "997331", "quantity": 1, "unit": "LIC", "rate": "28000.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Stainless Steel Gravity Roller 50mm x 600mm", "hsn_sac": "84313990", "quantity": 40, "unit": "NOS", "rate": "690.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Hydraulic Scissor Lift Table 500 Kg Capacity", "hsn_sac": "84279000", "quantity": 2, "unit": "NOS", "rate": "34500.00", "discount": "1000.00", "tax_rate": 18},
                {"description": "Compressed Air Inline Mist Separator Filter", "hsn_sac": "84213990", "quantity": 10, "unit": "NOS", "rate": "2250.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Godavari Clearing Bank", "account_number": "0001600160001601",
                "ifsc": "EXMP0001601", "upi_id": "godavari.test@exampleupi",
                "payment_terms": "45 days net from invoice date. Quote PNQ/2026-27/1601 on remittance.",
                "notes": "Synthetic v2.0 variation of INV-08: 14 items, 4 GST slabs, landscape P3, rotated P4, semantic collisions (27 & 18.00).",
                "authorized_signatory": "Authorized Signatory - Godavari Engineering (Fictional)",
            },
            "expected_edge_cases": ["14 line items", "Landscape Page 3", "90-deg rotated Page 4", "Semantic collisions (27, 18.00)", "3 date formats"],
            "validation_notes": ["Group C variation 1/3 modeled on INV-08."],
        },
        {
            "document_id": "INV-17", "reference_id": "INV-08", "group": "C",
            "filename": "INV-17_complex_multipage.pdf",
            "language": ["English"], "document_type": "digital", "expected_pages": 5,
            "tax_mode": "IGST", "apply_round_off": True, "other_charges": "12.00",
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "BLR/2026-27/1704", "invoice_date": "2026-10-22", "due_date": "21-Nov-2026",
                "po_number": "PO-2026-10-22-1704", "po_date": "22/10/2026", "currency": "INR",
                "invoice_type": "Tax Invoice (Consolidated Multi-Rate)", "place_of_supply": "Tamil Nadu (33)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Nandi Silicon Photonics & Cleanroom Systems Private Limited (Fictional)",
                "address": "Tower B, 7th Floor, Whitefield Hardware Park\nBengaluru, Karnataka - 560066",
                "gstin": "29AAAFN1704Q1Z7", "pan": "AAAFN1704Q", "state": "Karnataka", "state_code": "29",
                "email": "billing@nandi-fictional.example.in", "phone": "+91-90000-01701",
            },
            "buyer": {
                "name": "Adyar Microelectronics Fabrication Consortium Limited (Fictional)",
                "billing_address": "Plot 15, Tidel IT & Hardware Corridor\nChennai, Tamil Nadu - 600113",
                "shipping_address": "Cleanroom Annex 2, Sriperumbudur SIPCOT\nKanchipuram, Tamil Nadu - 602105",
                "gstin": "33AABFA1704R1Z5", "pan": "AABFA1704R", "state": "Tamil Nadu", "state_code": "33",
                "email": "ap@adyar-fab.example.com", "phone": "+91-90000-01702",
            },
            "raw_items": [
                {"description": "HEPA Fan Filter Unit FFU 1200x600mm\nEC brushless motor with differential pressure gauge", "hsn_sac": "84213920", "quantity": 12, "unit": "NOS", "rate": "19500.00", "discount": "1000.00", "tax_rate": 18},
                {"description": "ESD Safe Laminar Flow Clean Bench 4-Foot", "hsn_sac": "84213990", "quantity": 3, "unit": "NOS", "rate": "54000.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Laser Airborne Particle Counter 6-Channel", "hsn_sac": "90271000", "quantity": 2, "unit": "NOS", "rate": "48500.00", "discount": "1500.00", "tax_rate": 18},
                {"description": "Cleanroom Lint-Free Polyester Wipers (Pack of 150)", "hsn_sac": "63071090", "quantity": 45, "unit": "PCK", "rate": "620.00", "discount": "0.00", "tax_rate": 12},
                {"description": "Anti-Static Wrist Strap & Grounding Cord Kit", "hsn_sac": "85444299", "quantity": 50, "unit": "SET", "rate": "240.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Nitrogen Purge Storage Cabinet 800L Stainless", "hsn_sac": "94032090", "quantity": 2, "unit": "NOS", "rate": "62000.00", "discount": "2000.00", "tax_rate": 18},
                {"description": "Precision Chiller Unit 3 Ton Closed-Loop", "hsn_sac": "84186990", "quantity": 1, "unit": "SET", "rate": "128000.00", "discount": "3000.00", "tax_rate": 28},
                {"description": "Disposable Cleanroom Coverall Suit (XL)", "hsn_sac": "62101000", "quantity": 60, "unit": "PCS", "rate": "310.00", "discount": "0.00", "tax_rate": 5},
                {"description": "Tacky Sticky Floor Contamination Mat (30 Sheets)", "hsn_sac": "39181090", "quantity": 33, "unit": "PAD", "rate": "450.00", "discount": "0.00", "tax_rate": 5},
                {"description": "ISO Class 5 Cleanroom Validation & Airflow Audit", "hsn_sac": "998349", "quantity": 1, "unit": "JOB", "rate": "38000.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Differential Pressure Telemetry Software License", "hsn_sac": "997331", "quantity": 1, "unit": "LIC", "rate": "22000.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Stainless Steel Pass-Through Hatch Box 600mm", "hsn_sac": "73269099", "quantity": 4, "unit": "NOS", "rate": "16500.00", "discount": "0.00", "tax_rate": 18},
                {"description": "ULPA Replacement Filter Media Cartridge", "hsn_sac": "84213990", "quantity": 6, "unit": "NOS", "rate": "7200.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Nandi Corporate Bank", "account_number": "0001700170001704",
                "ifsc": "EXMP0001704", "upi_id": "nandi.test@exampleupi",
                "payment_terms": "45 days net from invoice date. Reference BLR/2026-27/1704.",
                "notes": "Synthetic v2.0 variation of INV-08: Inter-state IGST (29 -> 33), 13 items, landscape P3, rotated P4, semantic collisions (33 & 12.00).",
                "authorized_signatory": "Authorized Signatory - Nandi Photonics (Fictional)",
            },
            "expected_edge_cases": ["Inter-state IGST", "13 line items", "Landscape Page 3", "90-deg rotated Page 4", "Semantic collisions (33, 12.00)"],
            "validation_notes": ["Group C variation 2/3 modeled on INV-08 with IGST."],
        },
        {
            "document_id": "INV-18", "reference_id": "INV-08", "group": "C",
            "filename": "INV-18_complex_multipage.pdf",
            "language": ["English"], "document_type": "digital", "expected_pages": 5,
            "tax_mode": "CGST_SGST", "apply_round_off": True, "other_charges": "28.00",
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "AMD/2026-27/1809", "invoice_date": "2026-10-25", "due_date": "24-Nov-2026",
                "po_number": "PO-2026-10-25-1809", "po_date": "25/10/2026", "currency": "INR",
                "invoice_type": "Tax Invoice (Consolidated Multi-Rate)", "place_of_supply": "Gujarat (24)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Sabarmati Renewable Energy & Grid Storage Engineering Private Limited (Fictional)",
                "address": "Plot 44, Sanand GIDC Engineering Zone\nAhmedabad, Gujarat - 382110",
                "gstin": "24AAAFS1809S1Z9", "pan": "AAAFS1809S", "state": "Gujarat", "state_code": "24",
                "email": "billing@sabarmati-fictional.example.com", "phone": "+91-90000-01801",
            },
            "buyer": {
                "name": "Vadodara Petrochemical & Power Infrastructure Consortium Limited (Fictional)",
                "billing_address": "12, Makarpura GIDC Estate\nVadodara, Gujarat - 390010",
                "shipping_address": "Substation Yard 3, Savli Industrial Park\nVadodara, Gujarat - 391775",
                "gstin": "24AABFV1809T1Z3", "pan": "AABFV1809T", "state": "Gujarat", "state_code": "24",
                "email": "ap@vadodara-power.example.in", "phone": "+91-90000-01802",
            },
            "raw_items": [
                {"description": "Solar String Inverter 50 kW Three-Phase MPPT\nIP65 outdoor enclosure with DC isolator", "hsn_sac": "85044090", "quantity": 4, "unit": "NOS", "rate": "86000.00", "discount": "4000.00", "tax_rate": 12},
                {"description": "DC Surge Protection Device Type II 1000V", "hsn_sac": "85354010", "quantity": 24, "unit": "NOS", "rate": "1850.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Tinned Copper Solar DC Cable 6 sqmm (100m Coil)", "hsn_sac": "85444999", "quantity": 15, "unit": "COIL", "rate": "5400.00", "discount": "500.00", "tax_rate": 18},
                {"description": "MC4 Waterproof Solar Connector Pair", "hsn_sac": "85369090", "quantity": 100, "unit": "PAIR", "rate": "110.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Weatherproof AC Combiner Box 8-Way IP66", "hsn_sac": "85371000", "quantity": 6, "unit": "NOS", "rate": "9800.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Lithium Iron Phosphate Battery Module 48V 100Ah", "hsn_sac": "85076000", "quantity": 4, "unit": "NOS", "rate": "72000.00", "discount": "2000.00", "tax_rate": 28},
                {"description": "Bi-Facial Mono-PERC Solar PV Module 545Wp", "hsn_sac": "85414300", "quantity": 24, "unit": "NOS", "rate": "13500.00", "discount": "0.00", "tax_rate": 12},
                {"description": "Insulated Arc-Flash Safety Helmet with Visor", "hsn_sac": "65061090", "quantity": 16, "unit": "NOS", "rate": "1250.00", "discount": "0.00", "tax_rate": 5},
                {"description": "Dielectric High-Voltage Insulating Gloves", "hsn_sac": "40151900", "quantity": 16, "unit": "PAIR", "rate": "890.00", "discount": "0.00", "tax_rate": 5},
                {"description": "Grid Synchronization & Earthing Audit Service", "hsn_sac": "998349", "quantity": 1, "unit": "JOB", "rate": "34000.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Energy Yield Telemetry Gateway & Cloud Portal", "hsn_sac": "997331", "quantity": 1, "unit": "LIC", "rate": "19500.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Hot-Dip Galvanized Earthing Strip 25x3mm (25m)", "hsn_sac": "72111990", "quantity": 20, "unit": "ROLL", "rate": "1450.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Sabarmati Clearing Bank", "account_number": "0001800180001809",
                "ifsc": "EXMP0001809", "upi_id": "sabarmati.test@exampleupi",
                "payment_terms": "45 days net from invoice date. Quote AMD/2026-27/1809.",
                "notes": "Synthetic v2.0 variation of INV-08: 12 items, 4 GST slabs, landscape P3, rotated P4, semantic collisions (24 & 28.00).",
                "authorized_signatory": "Authorized Signatory - Sabarmati Energy (Fictional)",
            },
            "expected_edge_cases": ["12 line items", "Landscape Page 3", "90-deg rotated Page 4", "Semantic collisions (24, 28.00)", "3 date formats"],
            "validation_notes": ["Group C variation 3/3 modeled on INV-08."],
        },

        # ---------------- GROUP D (Reference: INV-07 Multilingual Hybrid) ----------------
        {
            "document_id": "INV-19", "reference_id": "INV-07", "group": "D",
            "filename": "INV-19_multilingual_hybrid.pdf",
            "language": ["English", "Hindi", "Gujarati"], "document_type": "hybrid", "expected_pages": 5,
            "tax_mode": "CGST_SGST", "apply_round_off": True, "other_charges": "450.00",
            "amount_words_languages": ["en", "hi"],
            "invoice_metadata": {
                "invoice_number": "SRT/2026-27/1901", "invoice_date": "28-Oct-2026", "due_date": "27-Nov-2026",
                "po_number": "PO-GJ-2026-1901", "po_date": None, "currency": "INR",
                "invoice_type": "Tax Invoice (Multilingual Hybrid)", "place_of_supply": "Gujarat (24)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Tapi Agro & Dairy Machinery Pvt. Ltd. (Fictional)",
                "address": "Plot 33, Sachin GIDC Industrial Zone\nSurat, Gujarat - 394230",
                "gstin": "24AAAFT1901U1Z4", "pan": "AAAFT1901U", "state": "Gujarat", "state_code": "24",
                "email": "dispatch@tapi-fictional.example.in", "phone": "+91-90000-01901",
            },
            "buyer": {
                "name": "Saurashtra Dairy Processing Co-op Ltd. (Fictional)",
                "billing_address": "Plot 9, Aji GIDC Phase II\nRajkot, Gujarat - 360003",
                "shipping_address": "Chilling Plant 2, Gondal Highway\nRajkot, Gujarat - 360004",
                "gstin": "24AABFS1901V1Z2", "pan": "AABFS1901V", "state": "Gujarat", "state_code": "24",
                "email": "ap@saurashtra-dairy.example.com", "phone": "+91-90000-01902",
            },
            "raw_items": [
                {"description": "SS-304 Milk Pasteurizer Plate Heat Exchanger\nCapacity 2000 LPH with digital PID controller", "hsn_sac": "84195090", "quantity": 1, "unit": "SET", "rate": "94000.00", "discount": "2000.00", "tax_rate": 18},
                {"description": "Sanitary Tri-Clamp Diaphragm Valve DN50\nFood-grade EPDM seat", "hsn_sac": "84818030", "quantity": 8, "unit": "NOS", "rate": "3850.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Inline Milk Fat & SNF Ultrasonic Analyzer", "hsn_sac": "90278990", "quantity": 2, "unit": "NOS", "rate": "24500.00", "discount": "500.00", "tax_rate": 18},
                {"description": "स्टेनलेस स्टील दूध संग्रहण कैन (क्षमता 40 लीटर)\nफूड-ग्रेड ढक्कन एवं हैंडल सहित", "hsn_sac": "73102990", "quantity": 20, "unit": "नग", "rate": "2650.00", "discount": "500.00", "tax_rate": 12},
                {"description": "डिजिटल दूध तापमान एवं घनत्व जांच किट\nस्वच्छता प्रमाणपत्र सहित", "hsn_sac": "90251990", "quantity": 10, "unit": "सेट", "rate": "1450.00", "discount": "0.00", "tax_rate": 18},
                {"description": "खाद्य-ग्रेड सिलिकॉन ट्रांसफर होज़ पाइप (10 मीटर)", "hsn_sac": "39173990", "quantity": 5, "unit": "रोल", "rate": "3200.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Tapi Test Bank", "account_number": "0001900190001901",
                "ifsc": "EXMP0001901", "upi_id": "tapi.test@exampleupi",
                "payment_terms": "50% advance, balance 50% within 30 days of delivery.",
                "notes": "ગુજરાતી નોંધ (Scanned Page 5): ડેરી મશીનરીની સ્થાપના પછી ગુણવત્તા ચકાસણી ફરજિયાત છે. આ કાલ્પનિક પરીક્ષણ બિલ છે.",
                "authorized_signatory": "અધિકૃત સહી / Authorized Signatory - Tapi Agro (Fictional)",
            },
            "expected_edge_cases": ["Hybrid PDF (P1,2,4 digital; P3,5 scanned 300 DPI)", "English + Hindi + Gujarati", "Mixed date format"],
            "validation_notes": ["Group D variation 1/3 modeled on INV-07."],
        },
        {
            "document_id": "INV-20", "reference_id": "INV-07", "group": "D",
            "filename": "INV-20_multilingual_hybrid.pdf",
            "language": ["English", "Hindi", "Gujarati"], "document_type": "hybrid", "expected_pages": 5,
            "tax_mode": "IGST", "apply_round_off": True, "other_charges": "550.00",
            "amount_words_languages": ["en", "hi"],
            "invoice_metadata": {
                "invoice_number": "NOI/2026-27/2005", "invoice_date": "30-Oct-2026", "due_date": "29-Nov-2026",
                "po_number": "PO-UP-2026-2005", "po_date": None, "currency": "INR",
                "invoice_type": "Tax Invoice (Multilingual Hybrid)", "place_of_supply": "Gujarat (24)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Yamuna Polymer & Extrusion Systems Pvt. Ltd. (Fictional)",
                "address": "Plot B-17, Sector 63 Industrial Area\nNoida, Uttar Pradesh - 201301",
                "gstin": "09AAAFY2005W1Z8", "pan": "AAAFY2005W", "state": "Uttar Pradesh", "state_code": "09",
                "email": "billing@yamuna-fictional.example.com", "phone": "+91-90000-02001",
            },
            "buyer": {
                "name": "Gandhinagar Bio-Packaging Solutions LLP (Fictional)",
                "billing_address": "Plot 28, Electronics & Packaging Zone\nGandhinagar, Gujarat - 382028",
                "shipping_address": "Warehouse B, Kalol GIDC\nGandhinagar, Gujarat - 382721",
                "gstin": "24AABFG2005X1Z6", "pan": "AABFG2005X", "state": "Gujarat", "state_code": "24",
                "email": "accounts@gandhinagar-pack.example.in", "phone": "+91-90000-02002",
            },
            "raw_items": [
                {"description": "Twin-Screw Plastic Granule Extruder Barrel\nNitrided alloy steel 65mm diameter", "hsn_sac": "84779000", "quantity": 2, "unit": "NOS", "rate": "41000.00", "discount": "1000.00", "tax_rate": 18},
                {"description": "PID Zone Temperature Controller 4-Channel\nWith K-type thermocouple sensors", "hsn_sac": "90328990", "quantity": 6, "unit": "NOS", "rate": "4600.00", "discount": "0.00", "tax_rate": 18},
                {"description": "High-Speed Film Slitting Circular Blade Set", "hsn_sac": "82089090", "quantity": 10, "unit": "SET", "rate": "2150.00", "discount": "250.00", "tax_rate": 18},
                {"description": "बायोडिग्रेडेबल पैकेजिंग दाना मिश्रण (25 किग्रा बोरी)\nप्रमाणित कम्पोस्टेबल ग्रेड", "hsn_sac": "39079990", "quantity": 15, "unit": "बोरी", "rate": "3400.00", "discount": "500.00", "tax_rate": 18},
                {"description": "औद्योगिक हीट सीलिंग टेफ्लॉन बेल्ट (5 मीटर पैक)", "hsn_sac": "59119090", "quantity": 12, "unit": "पैक", "rate": "850.00", "discount": "0.00", "tax_rate": 12},
                {"description": "डिजिटल फिल्म मोटाई मापक माइक्रोमीटर (0-10 मिमी)", "hsn_sac": "90173010", "quantity": 4, "unit": "नग", "rate": "2950.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Yamuna Test Bank", "account_number": "0002000200002005",
                "ifsc": "EXMP0002005", "upi_id": "yamuna.test@exampleupi",
                "payment_terms": "Net 30 days from date of dispatch.",
                "notes": "ગુજરાતી નોંધ (Scanned Page 5): આંતર-રાજ્ય માલ પરિવહન માટે ઈ-વે બિલ જોડવું ફરજિયાત છે. આ કાલ્પનિક પરીક્ષણ બિલ છે.",
                "authorized_signatory": "અધિકૃત સહી / Authorized Signatory - Yamuna Polymer (Fictional)",
            },
            "expected_edge_cases": ["Hybrid PDF (P1,2,4 digital; P3,5 scanned 300 DPI)", "Inter-state IGST (09 -> 24)", "English + Hindi + Gujarati"],
            "validation_notes": ["Group D variation 2/3 modeled on INV-07 with IGST."],
        },
        {
            "document_id": "INV-21", "reference_id": "INV-07", "group": "D",
            "filename": "INV-21_multilingual_hybrid.pdf",
            "language": ["English", "Hindi", "Gujarati"], "document_type": "hybrid", "expected_pages": 5,
            "tax_mode": "CGST_SGST", "apply_round_off": True, "other_charges": "350.00",
            "amount_words_languages": ["en", "hi"],
            "invoice_metadata": {
                "invoice_number": "IDR/2026-27/2109", "invoice_date": "03-Nov-2026", "due_date": "03-Dec-2026",
                "po_number": "PO-MP-2026-2109", "po_date": None, "currency": "INR",
                "invoice_type": "Tax Invoice (Multilingual Hybrid)", "place_of_supply": "Madhya Pradesh (23)", "reverse_charge": "No",
            },
            "seller": {
                "name": "Malwa Pharma & Clean Utilities Pvt. Ltd. (Fictional)",
                "address": "Plot 71, Pithampur Industrial Area Sector III\nIndore, Madhya Pradesh - 454775",
                "gstin": "23AAAFM2109Y1Z1", "pan": "AAAFM2109Y", "state": "Madhya Pradesh", "state_code": "23",
                "email": "billing@malwa-fictional.example.in", "phone": "+91-90000-02101",
            },
            "buyer": {
                "name": "Vindhya Formulation Labs Ltd. (Fictional)",
                "billing_address": "Plot 12, Govindpura Industrial Area\nBhopal, Madhya Pradesh - 462023",
                "shipping_address": "Warehouse 6, Mandideep Phase II\nRaisen, Madhya Pradesh - 462046",
                "gstin": "23AABFV2109Z1Z5", "pan": "AABFV2109Z", "state": "Madhya Pradesh", "state_code": "23",
                "email": "ap@vindhya-labs.example.com", "phone": "+91-90000-02102",
            },
            "raw_items": [
                {"description": "SS-316L Purified Water Storage Tank 1000L\nElectropolished internal finish with spray ball", "hsn_sac": "73090090", "quantity": 1, "unit": "NOS", "rate": "82000.00", "discount": "1500.00", "tax_rate": 18},
                {"description": "Sanitary Pressure Transmitter 0-10 Bar\n4-20mA HART protocol", "hsn_sac": "90262000", "quantity": 4, "unit": "NOS", "rate": "11500.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Membrane Cartridge Filter 0.22 Micron 10-Inch", "hsn_sac": "84219990", "quantity": 12, "unit": "PCS", "rate": "2400.00", "discount": "400.00", "tax_rate": 18},
                {"description": "प्रयोगशाला आटोक्लेव स्टरलाइज़र (क्षमता 75 लीटर)\nडिजिटल टाइमर एवं सुरक्षा वाल्व सहित", "hsn_sac": "84192090", "quantity": 1, "unit": "नग", "rate": "54000.00", "discount": "1000.00", "tax_rate": 18},
                {"description": "डिजिटल विश्लेषणात्मक तराजू (0.1 मिग्रा सटीकता)", "hsn_sac": "90160010", "quantity": 2, "unit": "नग", "rate": "18500.00", "discount": "0.00", "tax_rate": 18},
                {"description": "रासायनिक सुरक्षा चश्मा एवं मास्क सेट (10 का पैक)", "hsn_sac": "90049090", "quantity": 8, "unit": "पैक", "rate": "950.00", "discount": "0.00", "tax_rate": 12},
            ],
            "additional_information": {
                "bank_name": "Example Malwa Test Bank", "account_number": "0002100210002109",
                "ifsc": "EXMP0002109", "upi_id": "malwa.test@exampleupi",
                "payment_terms": "Net 30 days from invoice date.",
                "notes": "ગુજરાતી નોંધ (Scanned Page 5): ફાર્માસ્યુટિકલ સાધનો સાથે કેલિબ્રેશન પ્રમાણપત્ર આપવું જરૂરી છે. આ કાલ્પનિક પરીક્ષણ બિલ છે.",
                "authorized_signatory": "અધિકૃત સહી / Authorized Signatory - Malwa Pharma (Fictional)",
            },
            "expected_edge_cases": ["Hybrid PDF (P1,2,4 digital; P3,5 scanned 300 DPI)", "English + Hindi + Gujarati", "Intra-state MP (23) CGST+SGST"],
            "validation_notes": ["Group D variation 3/3 modeled on INV-07."],
        },
    ]


# ---------------------------------------------------------------------------
# HTML/CSS Renderers (Faithful to INV-01, INV-09, INV-08, INV-07)
# ---------------------------------------------------------------------------

BASE_CSS = """
@page {
    size: A4 portrait;
    margin: 14mm 12mm 16mm 12mm;
    @bottom-center {
        content: "Page " counter(page) " of " counter(pages) "  |  SYNTHETIC TEST DATA - FICTIONAL";
        font-family: 'Noto Sans', 'Noto Sans Devanagari', 'Noto Sans Gujarati', sans-serif;
        font-size: 7.5pt;
        color: #64748b;
    }
}
@page landscape_page {
    size: A4 landscape;
    margin: 12mm 12mm 15mm 12mm;
    @bottom-center {
        content: "Page " counter(page) " of " counter(pages) "  |  LANDSCAPE TAX SCHEDULE  |  SYNTHETIC TEST DATA";
        font-family: 'Noto Sans', sans-serif;
        font-size: 7.5pt;
        color: #64748b;
    }
}
* { box-sizing: border-box; }
body {
    font-family: 'Noto Sans', 'Noto Sans Devanagari', 'Noto Sans Gujarati', sans-serif;
    font-size: 9.2pt;
    line-height: 1.38;
    color: #0f172a;
    margin: 0;
}
.header-box { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #1e3a8a; padding-bottom: 8px; margin-bottom: 10px; }
.title { font-size: 16pt; font-weight: 700; color: #1e3a8a; margin: 0; }
.subtitle { font-size: 8.5pt; color: #475569; margin-top: 2px; }
.badge { background: #eef2ff; border: 1px solid #c7d2fe; color: #1e3a8a; padding: 4px 8px; font-size: 8pt; font-weight: 700; border-radius: 3px; }
.grid-2 { display: flex; gap: 10px; margin-bottom: 10px; }
.card { flex: 1; border: 1px solid #cbd5e1; border-radius: 3px; padding: 7px 9px; background: #ffffff; }
.card-title { font-size: 8.5pt; font-weight: 700; color: #1e3a8a; border-bottom: 1px solid #e2e8f0; padding-bottom: 3px; margin-bottom: 5px; text-transform: uppercase; }
.kv-row { margin-bottom: 2px; font-size: 8.8pt; }
.kv-label { font-weight: 700; color: #334155; }
table { width: 100%; border-collapse: collapse; margin-top: 6px; margin-bottom: 10px; font-size: 8.2pt; }
th { background: #1e3a8a; color: #ffffff; font-weight: 700; text-align: left; padding: 5px; border: 1px solid #1e3a8a; }
td { padding: 5px; border: 1px solid #cbd5e1; vertical-align: top; }
tr:nth-child(even) td { background: #f8fafc; }
.num { text-align: right; white-space: nowrap; }
.center { text-align: center; }
.summary-wrap { display: flex; gap: 12px; margin-top: 8px; page-break-inside: avoid; }
.summary-left { flex: 1.25; }
.summary-right { flex: 1; }
.totals-table td { padding: 4px 7px; font-size: 8.8pt; }
.grand-row td { background: #eff6ff !important; font-weight: 700; font-size: 10pt; color: #1e3a8a; border-top: 2px solid #1e3a8a; }
.words-box { border: 1px solid #cbd5e1; background: #f8fafc; padding: 7px 9px; margin-bottom: 8px; font-size: 8.8pt; }
.sign-box { border: 1px solid #cbd5e1; padding: 8px 10px; margin-top: 8px; text-align: right; min-height: 62px; page-break-inside: avoid; }
.page-break { page-break-before: always; }
.landscape-section { page: landscape_page; }
.small-note { font-size: 7.5pt; color: #475569; }
"""


def nl2br(s: Optional[str]) -> str:
    return (s or "").replace("\n", "<br/>")


def html_doc(body_html: str) -> str:
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{BASE_CSS}</style></head><body>{body_html}</body></html>"


def render_header_parties(spec: Dict[str, Any], include_po_date: bool = False) -> str:
    m, s, b = spec["invoice_metadata"], spec["seller"], spec["buyer"]
    po_date_row = f"<div class='kv-row'><span class='kv-label'>PO Date:</span> {m['po_date']}</div>" if include_po_date and m.get("po_date") else ""
    return f"""
    <div class='header-box'>
      <div><div class='title'>{m['invoice_type']}</div><div class='subtitle'>{s['name']}</div></div>
      <div style='text-align:right;'><div class='badge'>Invoice No.: {m['invoice_number']}</div>
        <div class='kv-row' style='margin-top:4px;'><span class='kv-label'>Invoice Date:</span> {m['invoice_date']}</div>
        <div class='kv-row'><span class='kv-label'>Due Date:</span> {m['due_date']}</div>
      </div>
    </div>
    <div class='grid-2'>
      <div class='card'><div class='card-title'>Seller Details</div>
        <div class='kv-row'><b>{s['name']}</b></div><div class='kv-row'>{nl2br(s['address'])}</div>
        <div class='kv-row'><span class='kv-label'>GSTIN:</span> {s['gstin']} &nbsp;|&nbsp; <span class='kv-label'>PAN:</span> {s['pan']}</div>
        <div class='kv-row'><span class='kv-label'>State:</span> {s['state']} ({s['state_code']})</div>
        <div class='kv-row'><span class='kv-label'>Email:</span> {s['email']} | <span class='kv-label'>Phone:</span> {s['phone']}</div>
      </div>
      <div class='card'><div class='card-title'>Invoice Metadata</div>
        <div class='kv-row'><span class='kv-label'>Invoice No.:</span> {m['invoice_number']}</div>
        <div class='kv-row'><span class='kv-label'>Invoice Date:</span> {m['invoice_date']}</div>
        <div class='kv-row'><span class='kv-label'>PO Number:</span> {m['po_number']}</div>
        {po_date_row}
        <div class='kv-row'><span class='kv-label'>Place of Supply:</span> {m['place_of_supply']}</div>
        <div class='kv-row'><span class='kv-label'>Reverse Charge:</span> {m['reverse_charge']}</div>
        <div class='kv-row'><span class='kv-label'>Currency:</span> {m['currency']}</div>
      </div>
    </div>
    <div class='grid-2'>
      <div class='card'><div class='card-title'>Buyer Details (Billing Address)</div>
        <div class='kv-row'><b>{b['name']}</b></div><div class='kv-row'>{nl2br(b['billing_address'])}</div>
        <div class='kv-row'><span class='kv-label'>GSTIN:</span> {b['gstin']}</div>
        <div class='kv-row'><span class='kv-label'>PAN:</span> {b['pan']}</div>
        <div class='kv-row'><span class='kv-label'>State:</span> {b['state']} ({b['state_code']})</div>
        <div class='kv-row'><span class='kv-label'>Email:</span> {b['email']} | <span class='kv-label'>Phone:</span> {b['phone']}</div>
      </div>
      <div class='card'><div class='card-title'>Shipping Address</div>
        <div class='kv-row'><b>{b['name']}</b></div><div class='kv-row'>{nl2br(b['shipping_address'])}</div>
        <div class='kv-row'><span class='kv-label'>Place of Supply:</span> {m['place_of_supply']}</div>
      </div>
    </div>
    """


def render_items_table(items: List[Dict[str, Any]], tax_mode: str, hi_labels: bool = False) -> str:
    is_igst = tax_mode == "IGST"
    if hi_labels:
        h_sr, h_desc, h_qty, h_unit, h_rate, h_disc, h_tax, h_pct, h_tot = (
            "क्र.", "विवरण (Description)", "मात्रा", "इकाई", "दर (₹)", "छूट (₹)", "करयोग्य मूल्य (₹)", "कर %", "कुल राशि (₹)"
        )
    else:
        h_sr, h_desc, h_qty, h_unit, h_rate, h_disc, h_tax, h_pct, h_tot = (
            "#", "Item Description", "Qty", "Unit", "Rate (₹)", "Disc. (₹)", "Taxable (₹)", "GST %", "Total (₹)"
        )
    tax_cols = "<th class='num'>IGST (₹)</th>" if is_igst else "<th class='num'>CGST (₹)</th><th class='num'>SGST (₹)</th>"
    rows = []
    for it in items:
        tax_cells = (
            f"<td class='num'>{indian_comma(d2(it['igst']))}</td>"
            if is_igst
            else f"<td class='num'>{indian_comma(d2(it['cgst']))}</td><td class='num'>{indian_comma(d2(it['sgst']))}</td>"
        )
        rows.append(
            f"<tr><td class='center'>{it['sr_no']}</td><td>{nl2br(it['description'])}</td><td class='center'>{it['hsn_sac']}</td>"
            f"<td class='num'>{it['quantity']}</td><td class='center'>{it['unit']}</td><td class='num'>{indian_comma(d2(it['rate']))}</td>"
            f"<td class='num'>{indian_comma(d2(it['discount']))}</td><td class='num'>{indian_comma(d2(it['taxable_value']))}</td>"
            f"<td class='center'>{it['tax_rate']:.0f}%</td>{tax_cells}<td class='num'><b>{indian_comma(d2(it['total_amount']))}</b></td></tr>"
        )
    return (
        f"<table><thead><tr><th class='center'>{h_sr}</th><th>{h_desc}</th><th class='center'>HSN/SAC</th>"
        f"<th class='num'>{h_qty}</th><th class='center'>{h_unit}</th><th class='num'>{h_rate}</th>"
        f"<th class='num'>{h_disc}</th><th class='num'>{h_tax}</th><th class='center'>{h_pct}</th>"
        f"{tax_cols}<th class='num'>{h_tot}</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )


def render_summary_footer(spec: Dict[str, Any], fin: Dict[str, Any], show_pre_round: bool = False) -> str:
    t, tx, ai = fin["totals"], fin["tax_details"], spec["additional_information"]
    is_igst = tx["tax_mode"] == "IGST"
    tax_rows = (
        f"<tr><td>IGST Total</td><td class='num'>{indian_comma(d2(tx['igst_total']))}</td></tr>"
        if is_igst
        else f"<tr><td>CGST Total</td><td class='num'>{indian_comma(d2(tx['cgst_total']))}</td></tr>"
             f"<tr><td>SGST Total</td><td class='num'>{indian_comma(d2(tx['sgst_total']))}</td></tr>"
    )
    other_row = f"<tr><td>Other Charges</td><td class='num'>{indian_comma(d2(t['other_charges']))}</td></tr>" if t["other_charges"] else ""
    pre_row = f"<tr><td>Pre-Rounding Total</td><td class='num'>{indian_comma(d2(t['pre_rounding_total']))}</td></tr>" if show_pre_round else ""
    rnd_val = d2(t["round_off"])
    rnd_str = ("+" + indian_comma(rnd_val)) if rnd_val > 0 else indian_comma(rnd_val)
    words_lines = "<br/>".join(f"<b>{k.upper()}:</b> {v}" for k, v in t["amount_in_words"].items())
    return f"""
    <div class='summary-wrap'>
      <div class='summary-left'>
        <div class='words-box'><div class='kv-label'>Amount in Words:</div><div>{words_lines}</div></div>
        <div class='card'><div class='card-title'>Bank &amp; Payment Details</div>
          <div class='kv-row'><span class='kv-label'>Bank:</span> {ai['bank_name']}</div>
          <div class='kv-row'><span class='kv-label'>A/C No.:</span> {ai['account_number']}</div>
          <div class='kv-row'><span class='kv-label'>IFSC:</span> {ai['ifsc']}</div>
          <div class='kv-row'><span class='kv-label'>UPI ID:</span> {ai['upi_id']}</div>
        </div>
      </div>
      <div class='summary-right'>
        <table class='totals-table' style='margin-top:0;'>
          <tr><td>Gross Subtotal</td><td class='num'>{indian_comma(d2(t['subtotal']))}</td></tr>
          <tr><td>Total Taxable Value</td><td class='num'>{indian_comma(d2(t['total_taxable_value']))}</td></tr>
          {tax_rows}{other_row}{pre_row}
          <tr><td>Round Off</td><td class='num'>{rnd_str}</td></tr>
          <tr class='grand-row'><td>Grand Total (INR)</td><td class='num'>₹ {indian_comma(d2(t['grand_total']))}</td></tr>
        </table>
      </div>
    </div>
    <div class='grid-2' style='margin-top:8px; page-break-inside:avoid;'>
      <div class='card' style='flex:1.4;'><div class='card-title'>Payment Terms &amp; Notes</div>
        <div class='kv-row'>{ai['payment_terms']}</div>
        <div class='kv-row small-note' style='margin-top:4px;'>{ai['notes']}</div>
      </div>
      <div class='sign-box' style='flex:1;'>
        <div class='small-note'>For {spec['seller']['name']}</div>
        <div style='margin-top:26px; font-weight:700; font-size:8.5pt;'>{ai['authorized_signatory']}</div>
        <div class='small-note'>Authorized Signatory</div>
      </div>
    </div>
    """


def pdf_to_scanned_pdf(src_pdf: Path, dst_pdf: Path, page_num: int, total_pages: int, seed_offset: int) -> None:
    """Render single-page PDF at 300 DPI with moderate scan noise/skew and exact Page X of Y footer."""
    rng = np.random.default_rng(2000 + seed_offset)
    with tempfile.TemporaryDirectory() as tmpdir:
        prefix = os.path.join(tmpdir, "page")
        subprocess.run(["pdftoppm", "-png", "-r", "300", str(src_pdf), prefix], check=True)
        png_path = sorted(Path(tmpdir).glob("page-*.png"))[0]
        img = cv2.imread(str(png_path), cv2.IMREAD_COLOR)
        h, w = img.shape[:2]
        angle = float(rng.uniform(-0.40, 0.40))
        M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        rotated = cv2.warpAffine(img, M, (w, h), borderValue=(248, 248, 246))
        noise = rng.normal(0, 4.2, rotated.shape).astype(np.int16)
        noisy = np.clip(rotated.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        pil_img = Image.fromarray(cv2.cvtColor(noisy, cv2.COLOR_BGR2RGB))

        # Patch footer to show Page X of Y cleanly
        arr = np.array(pil_img)
        bg_mean = arr[3350:3385, 900:1600, :].mean(axis=(0, 1))
        arr[3388:3445, 860:1640, :] = np.clip(bg_mean + rng.normal(0, 4.0, (57, 780, 3)), 0, 255).astype(np.uint8)
        patched = Image.fromarray(arr)
        draw = ImageDraw.Draw(patched)
        font = ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", 31)
        ftxt = f"Page {page_num} of {total_pages}  |  SYNTHETIC TEST DATA - FICTIONAL"
        bb = draw.textbbox((0, 0), ftxt, font=font)
        draw.text(((w - (bb[2] - bb[0])) // 2, 3401), ftxt, fill=(100, 116, 139), font=font)

        patched.save(str(dst_pdf), "PDF", resolution=300.0)


# ---------------------------------------------------------------------------
# Field-Aware Bounding-Box Extractor (P0-Fixed + Line-Item Coverage)
# ---------------------------------------------------------------------------

def norm_box(x0: float, top: float, x1: float, bottom: float, pw: float, ph: float) -> List[float]:
    return [
        round(max(0.0, min(1.0, x0 / pw)), 4),
        round(max(0.0, min(1.0, top / ph)), 4),
        round(max(0.0, min(1.0, x1 / pw)), 4),
        round(max(0.0, min(1.0, bottom / ph)), 4),
    ]


def trim_word_punct(page, word: Dict[str, Any]) -> Tuple[str, float, float, float, float]:
    raw = word["text"]
    stripped = raw.strip("()[]{},;:")
    if stripped == raw or not stripped:
        return raw, word["x0"], word["top"], word["x1"], word["bottom"]
    wx0, wtop, wx1, wbot = word["x0"] - 0.5, word["top"] - 0.5, word["x1"] + 0.5, word["bottom"] + 0.5
    chars = [c for c in page.chars if c["x0"] >= wx0 and c["x1"] <= wx1 and c["top"] >= wtop and c["bottom"] <= wbot and c["text"] not in "()[]{},;:"]
    if not chars:
        return raw, word["x0"], word["top"], word["x1"], word["bottom"]
    return (
        "".join(c["text"] for c in chars),
        min(c["x0"] for c in chars),
        min(c["top"] for c in chars),
        max(c["x1"] for c in chars),
        max(c["bottom"] for c in chars),
    )


def find_phrase_boxes(page, phrase: str, y_range: Optional[Tuple[float, float]] = None) -> List[List[float]]:
    if not phrase:
        return []
    pw, ph = float(page.width), float(page.height)
    words = page.extract_words() or []
    if y_range:
        words = [w for w in words if y_range[0] <= (w["top"] / ph) <= y_range[1]]
    if not words:
        return []
    words.sort(key=lambda w: (round(w["top"] / 4.0), w["x0"]))
    lines: List[List[Dict[str, Any]]] = []
    for w in words:
        if not lines or abs(w["top"] - lines[-1][0]["top"]) > 5.0:
            lines.append([w])
        else:
            lines[-1].append(w)
    toks = phrase.split()
    n = len(toks)
    res = []
    for line in lines:
        line.sort(key=lambda w: w["x0"])
        l_texts = [w["text"] for w in line]
        for i in range(len(l_texts) - n + 1):
            if l_texts[i : i + n] == toks:
                seg = line[i : i + n]
                res.append(norm_box(min(w["x0"] for w in seg), min(w["top"] for w in seg), max(w["x1"] for w in seg), max(w["bottom"] for w in seg), pw, ph))
    return res


def extract_boxes_from_page(page, pno: int, spec: Dict[str, Any], fin: Dict[str, Any], fields: Dict[str, List[Dict[str, Any]]], line_item_locs: Dict[int, Dict[str, Any]], source_tag: str) -> None:
    words = page.extract_words() or []
    if not words:
        return
    pw, ph = float(page.width), float(page.height)
    m, s, b, t, tx, ai = spec["invoice_metadata"], spec["seller"], spec["buyer"], fin["totals"], fin["tax_details"], spec["additional_information"]

    def add_f(key: str, bbox: List[float]):
        fields.setdefault(key, []).append({"page": pno, "bbox_normalized": bbox, "source": source_tag})

    for w in words:
        ct, cx0, ctop, cx1, cbot = trim_word_punct(page, w)
        if ct == m["invoice_number"]: add_f("invoice_metadata.invoice_number", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if ct == m["invoice_date"]: add_f("invoice_metadata.invoice_date", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if m.get("due_date") and ct == m["due_date"]: add_f("invoice_metadata.due_date", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if m.get("po_number") and ct == m["po_number"]: add_f("invoice_metadata.po_number", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if m.get("po_date") and ct == m["po_date"]: add_f("invoice_metadata.po_date", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if ct == s["gstin"]: add_f("seller.gstin", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if ct == b["gstin"]: add_f("buyer.gstin", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if s.get("pan") and ct == s["pan"]: add_f("seller.pan", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if b.get("pan") and ct == b["pan"]: add_f("buyer.pan", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if ct == s["email"]: add_f("seller.email", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if ct == s["phone"]: add_f("seller.phone", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if ct == b["email"]: add_f("buyer.email", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if ct == b["phone"]: add_f("buyer.phone", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if ct == ai["ifsc"]: add_f("additional_information.ifsc", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if ct == ai["account_number"]: add_f("additional_information.account_number", norm_box(cx0, ctop, cx1, cbot, pw, ph))
        if ai.get("upi_id") and ct == ai["upi_id"]: add_f("additional_information.upi_id", norm_box(cx0, ctop, cx1, cbot, pw, ph))

    for box in find_phrase_boxes(page, s["name"]): add_f("seller.name", box)
    for box in find_phrase_boxes(page, b["name"]): add_f("buyer.name", box)
    for box in find_phrase_boxes(page, m["place_of_supply"]): add_f("invoice_metadata.place_of_supply", box)
    for box in find_phrase_boxes(page, ai["bank_name"]): add_f("additional_information.bank_name", box)
    for box in find_phrase_boxes(page, ai["authorized_signatory"]): add_f("additional_information.authorized_signatory", box)
    for _, wtxt in t["amount_in_words"].items():
        for box in find_phrase_boxes(page, wtxt):
            add_f("totals.amount_in_words", box)

    words_sorted = sorted(words, key=lambda w: (round(w["top"] / 4.0), w["x0"]))
    lines: List[List[Dict[str, Any]]] = []
    for w in words_sorted:
        if not lines or abs(w["top"] - lines[-1][0]["top"]) > 5.0:
            lines.append([w])
        else:
            lines[-1].append(w)

    totals_map = [
        ("Subtotal", "totals.subtotal", indian_comma(d2(t["subtotal"]))),
        ("Total Taxable", "totals.total_taxable_value", indian_comma(d2(t["total_taxable_value"]))),
        ("CGST Total", "tax_details.cgst_total", indian_comma(d2(tx["cgst_total"])) if tx.get("cgst_total") is not None else None),
        ("SGST Total", "tax_details.sgst_total", indian_comma(d2(tx["sgst_total"])) if tx.get("sgst_total") is not None else None),
        ("IGST Total", "tax_details.igst_total", indian_comma(d2(tx["igst_total"])) if tx.get("igst_total") is not None else None),
        ("Other Charges", "totals.other_charges", indian_comma(d2(t["other_charges"])) if t.get("other_charges") else None),
        ("Pre-Rounding", "totals.pre_rounding_total", indian_comma(d2(t["pre_rounding_total"]))),
        ("Round Off", "totals.round_off", indian_comma(d2(t["round_off"]))),
        ("Grand Total", "totals.grand_total", indian_comma(d2(t["grand_total"]))),
    ]
    for line in lines:
        l_str = " ".join(w["text"] for w in line)
        for lbl_hint, fkey, val_str in totals_map:
            if val_str and (lbl_hint in l_str or (fkey == "totals.grand_total" and val_str in l_str)):
                for w in line:
                    ct, cx0, ctop, cx1, cbot = trim_word_punct(page, w)
                    if ct.lstrip("+") == val_str or ct == val_str:
                        add_f(fkey, norm_box(cx0, ctop, cx1, cbot, pw, ph))

    for it in fin["line_items"]:
        hsn = it["hsn_sac"]
        for line in lines:
            l_texts = [w["text"] for w in line]
            if hsn in l_texts and str(it["sr_no"]) in l_texts[:3]:
                row_y0 = line[0]["top"] - 2.0
                line_item_locs[it["sr_no"]]["page"] = pno
                line_item_locs[it["sr_no"]]["source"] = source_tag
                lf = line_item_locs[it["sr_no"]]["fields"]
                for w in line:
                    wt = w["text"]
                    bn = norm_box(w["x0"], w["top"], w["x1"], w["bottom"], pw, ph)
                    if wt == hsn: lf["hsn_sac"] = bn
                    elif wt == str(it["quantity"]) and "quantity" not in lf and w["x0"] > 0.35 * pw: lf["quantity"] = bn
                    elif wt == it["unit"] and "unit" not in lf: lf["unit"] = bn
                    elif wt == indian_comma(d2(it["rate"])) and "rate" not in lf: lf["rate"] = bn
                    elif wt == indian_comma(d2(it["discount"])) and "discount" not in lf: lf["discount"] = bn
                    elif wt == indian_comma(d2(it["taxable_value"])) and "taxable_value" not in lf: lf["taxable_value"] = bn
                    elif wt == f"{it['tax_rate']:.0f}%" and "tax_rate" not in lf: lf["tax_rate"] = bn
                    elif it.get("cgst") is not None and wt == indian_comma(d2(it["cgst"])) and "cgst" not in lf: lf["cgst"] = bn
                    elif it.get("sgst") is not None and wt == indian_comma(d2(it["sgst"])) and "sgst" not in lf and lf.get("cgst") != bn: lf["sgst"] = bn
                    elif it.get("igst") is not None and wt == indian_comma(d2(it["igst"])) and "igst" not in lf: lf["igst"] = bn
                    elif wt == indian_comma(d2(it["total_amount"])) and w["x0"] > 0.80 * pw: lf["total_amount"] = bn
                desc_first = it["description"].split("\n")[0]
                d_boxes = find_phrase_boxes(page, desc_first, y_range=(row_y0 / ph, (row_y0 + 18) / ph))
                if d_boxes:
                    lf["description"] = d_boxes[0]


# ---------------------------------------------------------------------------
# Main Generation Entrypoint
# ---------------------------------------------------------------------------

def generate_v2() -> None:
    INVOICES_DIR.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_DIR.mkdir(parents=True, exist_ok=True)
    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)

    specs = get_v2_specs()
    manifest_entries = []
    total_pages = 0

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for idx, spec in enumerate(specs):
            doc_id = spec["document_id"]
            grp = spec["group"]
            fin = compute_invoice_financials(spec)
            out_pdf = INVOICES_DIR / spec["filename"]
            fields: Dict[str, List[Dict[str, Any]]] = {}
            line_item_locs = {it["sr_no"]: {"sr_no": it["sr_no"], "page": None, "source": None, "fields": {}} for it in fin["line_items"]}

            if grp in ("A", "B"):
                items = fin["line_items"]
                split = max(1, len(items) // 2)
                p1 = render_header_parties(spec, include_po_date=(grp == "B")) + render_items_table(items[:split], spec["tax_mode"])
                p2 = (
                    f"<div class='small-note' style='margin-bottom:4px;'><b>Invoice No.:</b> {spec['invoice_metadata']['invoice_number']} (Continued)</div>"
                    + render_items_table(items[split:], spec["tax_mode"])
                    + render_summary_footer(spec, fin, show_pre_round=(grp == "B"))
                )
                HTML(string=html_doc(p1 + "<div class='page-break'></div>" + p2)).write_pdf(str(out_pdf))

            elif grp == "C":
                items = fin["line_items"]
                m, s, b = spec["invoice_metadata"], spec["seller"], spec["buyer"]
                rhdr = (
                    f"<div style='display:flex;justify-content:space-between;border-bottom:1px solid #94a3b8;padding-bottom:4px;margin-bottom:6px;font-size:8pt;'>"
                    f"<span><b>{s['name']}</b> | GSTIN: {s['gstin']}</span>"
                    f"<span><b>Invoice:</b> {m['invoice_number']} | <b>PO:</b> {m['po_number']} (PO Date: {m['po_date']})</span></div>"
                )
                p1 = render_header_parties(spec, include_po_date=False) + render_items_table(items[:3], spec["tax_mode"])
                p2 = rhdr + render_items_table(items[3:9], spec["tax_mode"])
                p3 = "<div class='landscape-section'>" + rhdr + f"<div style='font-size:10pt;font-weight:700;color:#1e3a8a;margin-bottom:4px;'>Continuation Schedule — Line Items 10 to {len(items)} (Landscape View)</div>" + render_items_table(items[9:], spec["tax_mode"]) + "</div>"

                slab_rows = ""
                is_igst = spec["tax_mode"] == "IGST"
                for rate in [5, 12, 18, 28]:
                    sub = [it for it in items if int(it["tax_rate"]) == rate]
                    tv = sum(d2(it["taxable_value"]) for it in sub)
                    tot = sum(d2(it["total_amount"]) for it in sub)
                    if is_igst:
                        ig = sum(d2(it["igst"] or 0) for it in sub)
                        slab_rows += f"<tr><td class='center'>{rate}%</td><td class='center'>{len(sub)}</td><td class='num'>{indian_comma(tv)}</td><td class='num'>{indian_comma(ig)}</td><td class='num'><b>{indian_comma(tot)}</b></td></tr>"
                    else:
                        cg = sum(d2(it["cgst"] or 0) for it in sub)
                        sg = sum(d2(it["sgst"] or 0) for it in sub)
                        slab_rows += f"<tr><td class='center'>{rate}%</td><td class='center'>{len(sub)}</td><td class='num'>{indian_comma(tv)}</td><td class='num'>{indian_comma(cg)}</td><td class='num'>{indian_comma(sg)}</td><td class='num'><b>{indian_comma(tot)}</b></td></tr>"
                slab_hdr = "<th>GST Slab</th><th>Line Items</th><th class='num'>Taxable Value (₹)</th>" + ("<th class='num'>IGST (₹)</th>" if is_igst else "<th class='num'>CGST (₹)</th><th class='num'>SGST (₹)</th>") + "<th class='num'>Slab Total (₹)</th>"
                p4 = (
                    "<div class='page-break'></div>" + rhdr
                    + "<div style='font-size:11pt;font-weight:700;color:#1e3a8a;margin:8px 0;'>GST Slab-Wise Tax Reconciliation (Rotated Page)</div>"
                    + f"<table><thead><tr>{slab_hdr}</tr></thead><tbody>{slab_rows}</tbody></table>"
                    + f"<div class='card' style='margin-top:10px;'><div class='card-title'>Buyer &amp; Seller Cross-Reference</div>"
                    + f"<div class='kv-row'><b>Seller:</b> {s['name']} (GSTIN: {s['gstin']})</div>"
                    + f"<div class='kv-row'><b>Buyer:</b> {b['name']} (GSTIN: {b['gstin']})</div>"
                    + f"<div class='kv-row'><b>Invoice:</b> {m['invoice_number']} | <b>Invoice Date:</b> {m['invoice_date']} | <b>Due Date:</b> {m['due_date']}</div></div>"
                )
                p5 = (
                    "<div class='page-break'></div>" + rhdr + render_summary_footer(spec, fin, show_pre_round=False)
                    + f"<div style='margin-top:160px;border-top:1px dashed #94a3b8;padding-top:6px;font-size:7.5pt;color:#334155;'>"
                    + f"<b>Boundary Verification Footer:</b> Invoice {m['invoice_number']} | Seller GSTIN: {s['gstin']} | Buyer GSTIN: {b['gstin']} | Grand Total: INR {indian_comma(d2(fin['totals']['grand_total']))}</div>"
                )
                raw_pdf = tmp / f"{doc_id}_raw.pdf"
                HTML(string=html_doc(p1 + "<div class='page-break'></div>" + p2 + p3 + p4 + p5)).write_pdf(str(raw_pdf))
                reader = PdfReader(str(raw_pdf))
                writer = PdfWriter()
                for pi, page in enumerate(reader.pages):
                    if pi == 3:
                        page.rotate(90)
                    writer.add_page(page)
                with open(out_pdf, "wb") as f:
                    writer.write(f)

            elif grp == "D":
                items = fin["line_items"]
                m, s = spec["invoice_metadata"], spec["seller"]
                p1_h = html_doc(render_header_parties(spec, include_po_date=False))
                p2_h = html_doc(f"<div class='small-note' style='margin-bottom:4px;'><b>Invoice No.:</b> {m['invoice_number']} — Digital Line Items (Page 2)</div>" + render_items_table(items[:3], spec["tax_mode"]))
                p3_h = html_doc(
                    f"<div style='font-size:11pt;font-weight:700;color:#1e3a8a;margin-bottom:6px;'>अतिरिक्त वस्तु विवरण (Additional Hindi Line Items - Scanned Page 3)</div>"
                    + f"<div class='small-note' style='margin-bottom:6px;'>चालान संख्या: {m['invoice_number']}</div>"
                    + render_items_table(items[3:], spec["tax_mode"], hi_labels=True)
                )
                p4_h = html_doc(f"<div style='font-size:11pt;font-weight:700;color:#1e3a8a;margin-bottom:6px;'>Tax Summary &amp; Bank Details (Digital Page 4)</div>" + render_summary_footer(spec, fin, show_pre_round=False))
                p5_h = html_doc(
                    f"<div style='font-size:12pt;font-weight:700;color:#1e3a8a;margin-bottom:8px;'>ચૂકવણીની શરતો અને નોંધ &amp; અધિકૃત સહી (Scanned Page 5)</div>"
                    + f"<div class='card'><div class='card-title'>ભરતિયા નંબર (Invoice No.): {m['invoice_number']}</div>"
                    + f"<div class='kv-row'><b>વેચનારની વિગતો (Seller):</b> {s['name']}</div>"
                    + f"<div class='kv-row'><b>જીએસટીઆઈએન (GSTIN):</b> {s['gstin']}</div>"
                    + f"<div class='kv-row' style='margin-top:8px;'>{spec['additional_information']['notes']}</div>"
                    + f"<div class='kv-row' style='margin-top:6px;'><b>મહાયોગ (Grand Total):</b> ₹ {indian_comma(d2(fin['totals']['grand_total']))}</div></div>"
                    + f"<div class='sign-box' style='margin-top:24px;'><div style='margin-top:28px;font-weight:700;'>{spec['additional_information']['authorized_signatory']}</div></div>"
                )
                p_files = []
                for pi, ph_html in enumerate([p1_h, p2_h, p3_h, p4_h, p5_h], start=1):
                    raw_p = tmp / f"{doc_id}_p{pi}.pdf"
                    HTML(string=ph_html).write_pdf(str(raw_p))
                    if pi in (3, 5):
                        # Extract pre-rasterization boxes for scanned page visible text
                        with pdfplumber.open(str(raw_p)) as rpdf:
                            extract_boxes_from_page(rpdf.pages[0], pi, spec, fin, fields, line_item_locs, "pre_raster_300dpi_verified")
                        scn_p = tmp / f"{doc_id}_p{pi}_scn.pdf"
                        pdf_to_scanned_pdf(raw_p, scn_p, page_num=pi, total_pages=5, seed_offset=idx * 10 + pi)
                        p_files.append(scn_p)
                    else:
                        p_files.append(raw_p)
                writer = PdfWriter()
                for pf in p_files:
                    for page in PdfReader(str(pf)).pages:
                        writer.add_page(page)
                with open(out_pdf, "wb") as f:
                    writer.write(f)

            # Extract digital page bounding boxes from final PDF
            with pdfplumber.open(str(out_pdf)) as pdf:
                actual_pages = len(pdf.pages)
                for pno, page in enumerate(pdf.pages, start=1):
                    extract_boxes_from_page(page, pno, spec, fin, fields, line_item_locs, "native_pdf_text")

            total_pages += actual_pages
            gt_data = {
                "document_id": doc_id,
                "reference_id": spec["reference_id"],
                "filename": spec["filename"],
                "language": spec["language"],
                "document_type": spec["document_type"],
                "page_count": actual_pages,
                "synthetic_data_disclaimer": "All entities, GSTINs, PANs, addresses, and bank details are fictional and synthetic for software testing only.",
                "invoice_metadata": spec["invoice_metadata"],
                "seller": spec["seller"],
                "buyer": spec["buyer"],
                "line_items": fin["line_items"],
                "tax_details": fin["tax_details"],
                "totals": fin["totals"],
                "additional_information": spec["additional_information"],
                "expected_edge_cases": spec["expected_edge_cases"],
                "validation_notes": spec["validation_notes"],
                "field_locations": {
                    "coordinate_system": "normalized_0_to_1_top_left",
                    "page_indexing": "1-based",
                    "box_scope": "value_only",
                    "rotated_page_handling": "Displayed coordinate space (post-/Rotate transformation).",
                    "fields": fields,
                    "line_items": [line_item_locs[k] for k in sorted(line_item_locs)],
                },
            }
            with open(GROUND_TRUTH_DIR / f"{doc_id}.json", "w", encoding="utf-8") as f:
                json.dump(gt_data, f, indent=2, ensure_ascii=False)

            manifest_entries.append({
                "document_id": doc_id,
                "reference_id": spec["reference_id"],
                "filename": f"invoices/{spec['filename']}",
                "document_type": spec["document_type"],
                "languages": spec["language"],
                "page_count": actual_pages,
                "expected_edge_cases": spec["expected_edge_cases"],
                "ground_truth_filename": f"ground_truth/{doc_id}.json",
                "validation_status": "generated",
            })

    manifest = {
        "dataset_version": "2.0.0",
        "disclaimer": "All companies, GSTINs, PANs, addresses, bank accounts, and contact details are 100% fictional and synthetic, intended exclusively for software testing.",
        "total_invoice_count": len(manifest_entries),
        "total_page_count": total_pages,
        "invoices": manifest_entries,
    }
    with open(MANIFESTS_DIR / "dataset_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"Generated {len(manifest_entries)} v2.0 invoices totaling {total_pages} pages.")


if __name__ == "__main__":
    generate_v2()
