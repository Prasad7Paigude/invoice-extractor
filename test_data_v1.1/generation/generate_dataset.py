#!/usr/bin/env python3
"""
Deterministic Synthetic Multilingual Indian GST Invoice PDF & Ground-Truth Generator.

All companies, GSTINs, PANs, addresses, bank accounts, IFSCs, UPI IDs, emails,
and phone numbers in this script are 100% FICTIONAL and SYNTHETIC, intended
exclusively for software testing. Synthetic GSTINs are syntactically realistic
but do NOT represent valid registered taxpayers.
"""

import json
import os
import random
import subprocess
import tempfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
import pdfplumber
from PIL import Image
from pypdf import PdfReader, PdfWriter
from weasyprint import HTML

# Deterministic seeds
random.seed(42)
np.random.seed(42)

BASE_DIR = Path(__file__).resolve().parent.parent
INVOICES_DIR = BASE_DIR / "invoices"
GROUND_TRUTH_DIR = BASE_DIR / "ground_truth"
MANIFESTS_DIR = BASE_DIR / "manifests"


# ---------------------------------------------------------------------------
# Formatting & Number-to-Words Helpers (English, Hindi, Marathi, Gujarati)
# ---------------------------------------------------------------------------

def d2(val: Any) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def indian_comma(val: Decimal) -> str:
    """Format Decimal in Indian numbering system: 12,34,567.89"""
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
            parts.append(f"{_en_below_100(lakh)} Lakh")
        if thousand:
            parts.append(f"{_en_below_100(thousand)} Thousand")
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


_MR_0_99 = [
    "शून्य", "एक", "दोन", "तीन", "चार", "पाच", "सहा", "सात", "आठ", "नऊ",
    "दहा", "अकरा", "बारा", "तेरा", "चौदा", "पंधरा", "सोळा", "सतरा", "अठरा", "एकोणीस",
    "वीस", "एकवीस", "बावीस", "तेवीस", "चोवीस", "पंचवीस", "सव्वीस", "सत्तावीस", "अठ्ठावीस", "एकोणतीस",
    "तीस", "एकतीस", "बत्तीस", "तेहतीस", "चौतीस", "पस्तीस", "छत्तीस", "सदतीस", "अडतीस", "एकोणचाळीस",
    "चाळीस", "एक्केचाळीस", "बेचाळीस", "त्रेचाळीस", "चव्वेचाळीस", "पंचेचाळीस", "सेहेचाळीस", "सत्तेचाळीस", "अठ्ठेचाळीस", "एकोणपन्नास",
    "पन्नास", "एक्कावन्न", "बावन्न", "त्रेपन्न", "चोपन्न", "पंचावन्न", "छप्पन्न", "सत्तावन्न", "अठ्ठावन्न", "एकोणसाठ",
    "साठ", "एकसष्ट", "बासष्ट", "त्रेसष्ट", "चौसष्ट", "पासष्ट", "सहासष्ट", "सदुसष्ट", "अडुसष्ट", "एकोणसत्तर",
    "सत्तर", "एक्काहत्तर", "बाहत्तर", "त्र्याहत्तर", "चौऱ्याहत्तर", "पंच्याहत्तर", "शहात्तर", "सत्याहत्तर", "अठ्ठ्याहत्तर", "एकोणऐंशी",
    "ऐंशी", "एक्क्याऐंशी", "ब्याऐंशी", "त्र्याऐंशी", "चौऱ्याऐंशी", "पंच्याऐंशी", "शहाऐंशी", "सत्याऐंशी", "अठ्ठ्याऐंशी", "एकोणनव्वद",
    "नव्वद", "एक्क्याण्णव", "ब्याण्णव", "त्र्याण्णव", "चौऱ्याण्णव", "पंच्याण्णव", "शहाण्णव", "सत्याण्णव", "अठ्ठ्याण्णव", "नव्व्याण्णव"
]


def _mr_below_1000(n: int) -> str:
    if n < 100:
        return _MR_0_99[n] if n > 0 else ""
    rem = n % 100
    h = n // 100
    prefix = "एकशे" if h == 1 else f"{_MR_0_99[h]}शे"
    return prefix + (f" {_MR_0_99[rem]}" if rem else "")


def num_to_words_mr(amount: Decimal) -> str:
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
            parts.append(f"{_mr_below_1000(crore)} कोटी")
        if lakh:
            parts.append(f"{_MR_0_99[lakh]} लाख")
        if thousand:
            parts.append(f"{_MR_0_99[thousand]} हजार")
        if rest:
            parts.append(_mr_below_1000(rest))
        words = " ".join(parts)
    if paise:
        return f"रुपये {words} आणि {_MR_0_99[paise]} पैसे फक्त"
    return f"रुपये {words} फक्त"


_GU_0_99 = [
    "શૂન્ય", "એક", "બે", "ત્રણ", "ચાર", "પાંચ", "છ", "સાત", "આઠ", "નવ",
    "દસ", "અગિયાર", "બાર", "તેર", "ચૌદ", "પંદર", "સોળ", "સત્તર", "અઢાર", "ઓગણીસ",
    "વીસ", "એકવીસ", "બાવીસ", "તેવીસ", "ચોવીસ", "પચ્ચીસ", "છવ્વીસ", "સત્તાવીસ", "અઠ્ઠાવીસ", "ઓગણત્રીસ",
    "ત્રીસ", "એકત્રીસ", "બત્રીસ", "તેત્રીસ", "ચોત્રીસ", "પાંત્રીસ", "છત્રીસ", "સડત્રીસ", "અડત્રીસ", "ઓગણચાલીસ",
    "ચાલીસ", "એકતાલીસ", "બેતાલીસ", "તેતાલીસ", "ચુંમાલીસ", "પિસ્તાલીસ", "છેતાલીસ", "સુડતાલીસ", "અડતાલીસ", "ઓગણપચાસ",
    "પચાસ", "એકાવન", "બાવન", "ત્રેપન", "ચોપન", "પંચાવન", "છપ્પન", "સત્તાવન", "અઠ્ઠાવન", "ઓગણસાઠ",
    "સાઠ", "એકસઠ", "બાસઠ", "ત્રેસઠ", "ચોસઠ", "પાંસઠ", "છાસઠ", "સડસઠ", "અડસઠ", "ઓગણસિત્તેર",
    "સિત્તેર", "એકોતેર", "બોતેર", "તોતેર", "ચુંમોતેર", "પંચોતેર", "છોતેર", "સિત્યોતેર", "ઇઠ્યોતેર", "ઓગણએંસી",
    "એંસી", "એક્યાસી", "બ્યાસી", "ત્યાસી", "ચોર્યાસી", "પંચ્યાસી", "છ્યાસી", "સિત્યાસી", "ઇઠ્યાસી", "નેવ્યાસી",
    "નેવું", "એકાણું", "બાણું", "ત્રાણું", "ચોરાણું", "પંચાણું", "છન્નું", "સત્તાણું", "અઠ્ઠાણું", "નવ્વાણું"
]


def _gu_below_1000(n: int) -> str:
    if n < 100:
        return _GU_0_99[n] if n > 0 else ""
    rem = n % 100
    return f"{_GU_0_99[n // 100]} સો" + (f" {_GU_0_99[rem]}" if rem else "")


def num_to_words_gu(amount: Decimal) -> str:
    amount = d2(amount)
    whole = int(amount)
    paise = int((amount - whole) * 100)
    if whole == 0:
        words = "શૂન્ય"
    else:
        parts = []
        crore = whole // 10000000
        whole %= 10000000
        lakh = whole // 100000
        whole %= 100000
        thousand = whole // 1000
        rest = whole % 1000
        if crore:
            parts.append(f"{_gu_below_1000(crore)} કરોડ")
        if lakh:
            parts.append(f"{_GU_0_99[lakh]} લાખ")
        if thousand:
            parts.append(f"{_GU_0_99[thousand]} હજાર")
        if rest:
            parts.append(_gu_below_1000(rest))
        words = " ".join(parts)
    if paise:
        return f"રૂપિયા {words} અને {_GU_0_99[paise]} પૈસા પૂરા"
    return f"રૂપિયા {words} પૂરા"


# ---------------------------------------------------------------------------
# Financial Computation Engine
# ---------------------------------------------------------------------------

def compute_invoice_financials(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Compute line-item taxes, totals, round-off, and amount-in-words deterministically."""
    inter_state = spec["tax_mode"] == "IGST"
    computed_items = []
    subtotal = Decimal("0.00")
    total_taxable = Decimal("0.00")
    cgst_total = Decimal("0.00")
    sgst_total = Decimal("0.00")
    igst_total = Decimal("0.00")
    cess_total = Decimal("0.00")

    for idx, item in enumerate(spec["raw_items"], start=1):
        qty = Decimal(str(item["quantity"]))
        rate = d2(item["rate"])
        discount = d2(item.get("discount", "0.00"))
        gross = d2(qty * rate)
        taxable = d2(gross - discount)
        tax_rate = Decimal(str(item["tax_rate"]))
        cess_rate = Decimal(str(item.get("cess_rate", "0")))

        if inter_state:
            cgst = Decimal("0.00")
            sgst = Decimal("0.00")
            igst = d2(taxable * tax_rate / Decimal("100"))
        else:
            half_rate = tax_rate / Decimal("2")
            cgst = d2(taxable * half_rate / Decimal("100"))
            sgst = d2(taxable * half_rate / Decimal("100"))
            igst = Decimal("0.00")

        cess = d2(taxable * cess_rate / Decimal("100")) if cess_rate > 0 else Decimal("0.00")
        line_total = d2(taxable + cgst + sgst + igst + cess)

        subtotal += gross
        total_taxable += taxable
        cgst_total += cgst
        sgst_total += sgst
        igst_total += igst
        cess_total += cess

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
            "cess": float(cess) if cess > 0 else None,
            "total_amount": float(line_total),
        })

    other_charges = d2(spec.get("other_charges", "0.00"))
    pre_round = d2(total_taxable + cgst_total + sgst_total + igst_total + cess_total + other_charges)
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
    if "mr" in words_lang:
        amount_words["mr"] = num_to_words_mr(grand_total)
    if "gu" in words_lang:
        amount_words["gu"] = num_to_words_gu(grand_total)

    return {
        "line_items": computed_items,
        "tax_details": {
            "tax_mode": spec["tax_mode"],
            "cgst_total": float(d2(cgst_total)) if not inter_state else None,
            "sgst_total": float(d2(sgst_total)) if not inter_state else None,
            "igst_total": float(d2(igst_total)) if inter_state else None,
            "cess_total": float(d2(cess_total)) if cess_total > 0 else None,
            "total_tax": float(d2(cgst_total + sgst_total + igst_total + cess_total)),
        },
        "totals": {
            "currency": "INR",
            "subtotal": float(d2(subtotal)),
            "total_taxable_value": float(d2(total_taxable)),
            "other_charges": float(other_charges) if other_charges > 0 else None,
            "round_off": float(round_off) if spec.get("apply_round_off", True) else None,
            "grand_total": float(d2(grand_total)),
            "amount_in_words": amount_words,
        },
    }


# ---------------------------------------------------------------------------
# Centralized Fictional Invoice Specifications (INV-01 .. INV-08)
# ---------------------------------------------------------------------------

def get_invoice_specs() -> List[Dict[str, Any]]:
    return [
        # INV-01: Standard English Digital Invoice (2 pages)
        {
            "document_id": "INV-01",
            "filename": "INV-01_english_digital.pdf",
            "language": ["English"],
            "document_type": "digital",
            "expected_pages": 2,
            "tax_mode": "CGST_SGST",
            "apply_round_off": True,
            "other_charges": "0.00",
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "EXM/2026-27/0101",
                "invoice_date": "12/11/2026",
                "due_date": "12/12/2026",
                "po_number": "PO-SYN-2026-8841",
                "currency": "INR",
                "invoice_type": "Tax Invoice",
                "place_of_supply": "Maharashtra (27)",
                "reverse_charge": "No",
            },
            "seller": {
                "name": "Sahyadri Precision Components Pvt. Ltd. (Fictional)",
                "address": "Plot F-14, MIDC Bhosari Industrial Area\nSector 7, Pimpri-Chinchwad\nPune, Maharashtra - 411026",
                "gstin": "27AAAFS0001A1Z5",
                "pan": "AAAFS0001A",
                "state": "Maharashtra",
                "state_code": "27",
                "email": "billing@sahyadri-fictional.example.com",
                "phone": "+91-90000-00101",
            },
            "buyer": {
                "name": "Deccan Automation Systems Ltd. (Fictional)",
                "billing_address": "Suite 402, Tech Park Tower B\nHinjewadi Phase II\nPune, Maharashtra - 411057",
                "shipping_address": "Gate 3, Warehouse Block C, Chakan MIDC\nTaluka Khed, Pune, Maharashtra - 410501",
                "gstin": "27AABFD0002B1Z3",
                "pan": "AABFD0002B",
                "state": "Maharashtra",
                "state_code": "27",
                "email": "accounts@deccan-auto.example.in",
                "phone": "+91-90000-00102",
            },
            "raw_items": [
                {"description": "CNC Machined Aluminum Housing Block (Grade 6061-T6)", "hsn_sac": "76169990", "quantity": 25, "unit": "PCS", "rate": "1450.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Industrial Proximity Sensor M12 NPN Shielded", "hsn_sac": "85365090", "quantity": 40, "unit": "NOS", "rate": "680.00", "discount": "200.00", "tax_rate": 18},
                {"description": "Stainless Steel Fastener Kit M8x30 (Pack of 50)", "hsn_sac": "73181500", "quantity": 15, "unit": "BOX", "rate": "920.00", "discount": "0.00", "tax_rate": 18},
                {"description": "PLC DIN Rail Power Supply 24V DC 5A", "hsn_sac": "85044090", "quantity": 8, "unit": "NOS", "rate": "3250.00", "discount": "400.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example National Test Bank",
                "account_number": "0000100100001001",
                "ifsc": "EXMP0001001",
                "upi_id": "sahyadri.test@exampleupi",
                "payment_terms": "Net 30 days from invoice date. Interest @ 18% p.a. on overdue balances.",
                "notes": "Synthetic test invoice for baseline digital extraction and bounding-box verification.",
                "authorized_signatory": "Authorized Signatory - Sahyadri Precision (Fictional)",
            },
            "expected_edge_cases": [
                "Separate billing and shipping addresses",
                "Line-item discounts",
                "Indian comma-formatted currency values",
                "Amount in words",
                "Multiline addresses",
            ],
            "validation_notes": [
                "Baseline digital English GST invoice (intra-state Maharashtra 27, CGST 9% + SGST 9%).",
                "All identifiers are synthetic and fictional.",
            ],
        },

        # INV-02: English + Hindi Invoice (3 pages, digital)
        {
            "document_id": "INV-02",
            "filename": "INV-02_english_hindi.pdf",
            "language": ["English", "Hindi"],
            "document_type": "digital",
            "expected_pages": 3,
            "tax_mode": "CGST_SGST",
            "apply_round_off": True,
            "other_charges": "450.00",
            "amount_words_languages": ["hi", "en"],
            "invoice_metadata": {
                "invoice_number": "HIN/2026-27/0204",
                "invoice_date": "15/11/2026",
                "due_date": "30/11/2026",
                "po_number": "PO-HIN-2026-3310",
                "currency": "INR",
                "invoice_type": "कर चालान / Tax Invoice",
                "place_of_supply": "उत्तर प्रदेश / Uttar Pradesh (09)",
                "reverse_charge": "नहीं / No",
            },
            "seller": {
                "name": "अवध कृषि एवं खाद्य उपकरण प्राइवेट लिमिटेड (काल्पनिक)",
                "address": "प्लॉट संख्या 18, औद्योगिक क्षेत्र फेज़-2\nअमौसी रोड, लखनऊ\nउत्तर प्रदेश - 226008",
                "gstin": "09AAAFA0003C1Z2",
                "pan": "AAAFA0003C",
                "state": "उत्तर प्रदेश (Uttar Pradesh)",
                "state_code": "09",
                "email": "sampark@awadh-fictional.example.in",
                "phone": "+91-90000-00201",
            },
            "buyer": {
                "name": "गोमती सहकारी विपणन संघ लिमिटेड (काल्पनिक)",
                "billing_address": "भवन संख्या 45, गोमती नगर विस्तार\nसेक्टर 4, लखनऊ\nउत्तर प्रदेश - 226010",
                "shipping_address": "केंद्रीय गोदाम संख्या 2, सीतापुर रोड\nलखनऊ, उत्तर प्रदेश - 226021",
                "gstin": "09AABFG0004D1Z8",
                "pan": "AABFG0004D",
                "state": "उत्तर प्रदेश (Uttar Pradesh)",
                "state_code": "09",
                "email": "lekha@gomti-coop.example.com",
                "phone": "+91-90000-00202",
            },
            "raw_items": [
                {"description": "स्वचालित अनाज सफाई एवं ग्रेडिंग मशीन (क्षमता: 2 टन प्रति घंटा)\nमॉडल: AKG-200 स्टेनलेस स्टील बॉडी", "hsn_sac": "84371000", "quantity": 2, "unit": "नग", "rate": "48500.00", "discount": "1500.00", "tax_rate": 12},
                {"description": "डिजिटल नमी मापक यंत्र (गेहूँ, धान एवं मक्का हेतु)\nकैलिब्रेशन प्रमाणपत्र सहित", "hsn_sac": "90278990", "quantity": 6, "unit": "नग", "rate": "4200.00", "discount": "0.00", "tax_rate": 18},
                {"description": "जूट बोरी सिलाई मशीन पोर्टेबल हैवी-ड्यूटी\nमोटर क्षमता: 180 वॉट, एसी 220 वोल्ट", "hsn_sac": "84522900", "quantity": 4, "unit": "नग", "rate": "6800.00", "discount": "400.00", "tax_rate": 18},
                {"description": "इलेक्ट्रॉनिक प्लेटफॉर्म तराजू (क्षमता 500 किग्रा)\nएलईडी डिस्प्ले एवं बैटरी बैकअप सहित", "hsn_sac": "84238290", "quantity": 3, "unit": "नग", "rate": "11500.00", "discount": "0.00", "tax_rate": 18},
                {"description": "सौर ऊर्जा चालित कीट नियंत्रण प्रकाश जाल\nखेतों में उपयोग हेतु वाटरप्रूफ इकाई", "hsn_sac": "85395200", "quantity": 10, "unit": "सेट", "rate": "2350.00", "discount": "500.00", "tax_rate": 12},
                {"description": "एचडीपीई जलरोधी तिरपाल (18 x 24 फीट, 250 जीएसएम)", "hsn_sac": "39269099", "quantity": 12, "unit": "नग", "rate": "1850.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "सैंपल स्टेट टेस्ट बैंक (Example Bank)",
                "account_number": "0000200200002002",
                "ifsc": "EXMP0002002",
                "upi_id": None,
                "payment_terms": "माल प्राप्ति के 15 दिनों के भीतर भुगतान अनिवार्य है।",
                "notes": "यह एक काल्पनिक द्विभाषी (अंग्रेजी + हिंदी) परीक्षण चालान है। सभी विवरण केवल सॉफ्टवेयर परीक्षण हेतु हैं।",
                "authorized_signatory": "अधिकृत हस्ताक्षरकर्ता - अवध कृषि उपकरण (काल्पनिक)",
            },
            "expected_edge_cases": [
                "Bilingual English metadata with Devanagari Hindi labels and descriptions",
                "Multiple tax rates (12% and 18%)",
                "Multiline Hindi addresses and product descriptions",
                "Amount in words in both Hindi and English",
                "Tables spanning pages (3-page layout)",
                "Missing optional field (upi_id: null)",
            ],
            "validation_notes": [
                "Genuine Unicode Devanagari rendered via Noto Sans Devanagari.",
                "Intra-state Uttar Pradesh (09) CGST + SGST.",
            ],
        },

        # INV-03: English + Marathi Invoice (2 pages, digital)
        {
            "document_id": "INV-03",
            "filename": "INV-03_english_marathi.pdf",
            "language": ["English", "Marathi"],
            "document_type": "digital",
            "expected_pages": 2,
            "tax_mode": "CGST_SGST",
            "apply_round_off": True,
            "other_charges": "0.00",
            "amount_words_languages": ["mr"],
            "invoice_metadata": {
                "invoice_number": "MAR/2026-27/0309",
                "invoice_date": "18/11/2026",
                "due_date": "03/12/2026",
                "po_number": "PO-MR-2026-5521",
                "currency": "INR",
                "invoice_type": "कर बीजक (Tax Invoice)",
                "place_of_supply": "महाराष्ट्र / Maharashtra (27)",
                "reverse_charge": "नाही / No",
            },
            "seller": {
                "name": "शिवनेरी मुद्रण व पॅकेजिंग उद्योग प्रा. लि. (काल्पनिक)",
                "address": "गट क्र. 82, सातारा रोड औद्योगिक वसाहत\nधनकवडी, पुणे\nमहाराष्ट्र - 411043",
                "gstin": "27AAAFS0005E1Z1",
                "pan": "AAAFS0005E",
                "state": "महाराष्ट्र (Maharashtra)",
                "state_code": "27",
                "email": "mahiti@shivneri-fictional.example.in",
                "phone": "+91-90000-00301",
            },
            "buyer": {
                "name": "कोकण सेंद्रिय अन्न प्रक्रिया सहकारी संस्था (काल्पनिक)",
                "billing_address": "प्लॉट नं. 12, कुडाळ एमआयडीसी\nसिंधुदुर्ग, महाराष्ट्र - 416520",
                "shipping_address": "प्लॉट नं. 12, कुडाळ एमआयडीसी\nसिंधुदुर्ग, महाराष्ट्र - 416520",
                "gstin": "27AABFK0006F1Z9",
                "pan": None,
                "state": "महाराष्ट्र (Maharashtra)",
                "state_code": "27",
                "email": "kharedi@kokan-organic.example.com",
                "phone": "+91-90000-00302",
            },
            "raw_items": [
                {"description": "लॅमिनेटेड पॅकेजिंग पाऊच (५०० ग्रॅम क्षमतेचे, झिप-लॉकसह)", "hsn_sac": "39232990", "quantity": 5000, "unit": "नग", "rate": "6.50", "discount": "500.00", "tax_rate": 18},
                {"description": "करुगेटेड कार्डबोर्ड बॉक्स (५-प्लाय, १२ x १० x ८ इंच)", "hsn_sac": "48191010", "quantity": 800, "unit": "नग", "rate": "42.00", "discount": "600.00", "tax_rate": 12},
                {"description": "वॉटरप्रूफ उत्पाद लेबल स्टिकर्स (मल्टीकलर ऑफसेट छपाई)", "hsn_sac": "48211020", "quantity": 10000, "unit": "नग", "rate": "1.20", "discount": "0.00", "tax_rate": 18},
                {"description": "फूड-ग्रेड बटर पेपर रॅपिंग शीट्स (१००० शीट्सचा बंडल)", "hsn_sac": "48064000", "quantity": 20, "unit": "बंडल", "rate": "950.00", "discount": "0.00", "tax_rate": 12},
            ],
            "additional_information": {
                "bank_name": "सॅम्पल महाराष्ट्र टेस्ट बँक",
                "account_number": "0000300300003003",
                "ifsc": "EXMP0003003",
                "upi_id": None,
                "payment_terms": "बीजक तारखेपासून १५ दिवसांत आरटीजीएस/एनईएफटी द्वारे देयक जमा करावे.",
                "notes": "हे केवळ सॉफ्टवेअर चाचणीसाठी तयार केलेले काल्पनिक मराठी कर बीजक आहे.",
                "authorized_signatory": "अधिकृत स्वाक्षरी - शिवनेरी मुद्रण (काल्पनिक)",
            },
            "expected_edge_cases": [
                "Natural Marathi vocabulary (कर बीजक, खरेदीदार, अक्षरी रक्कम, सवलत)",
                "Marathi amount in words",
                "Multiple tax rates (12% and 18%)",
                "Missing optional fields (buyer.pan: null, upi_id: null)",
            ],
            "validation_notes": [
                "Uses natural Marathi terminology distinct from Hindi.",
                "Intra-state Maharashtra (27) CGST + SGST.",
            ],
        },

        # INV-04: English + Gujarati Invoice (2 pages, digital, IGST inter-state)
        {
            "document_id": "INV-04",
            "filename": "INV-04_english_gujarati.pdf",
            "language": ["English", "Gujarati"],
            "document_type": "digital",
            "expected_pages": 2,
            "tax_mode": "IGST",
            "apply_round_off": True,
            "other_charges": "750.00",
            "amount_words_languages": ["gu", "en"],
            "invoice_metadata": {
                "invoice_number": "GUJ/2026-27/0412",
                "invoice_date": "20/11/2026",
                "due_date": None,
                "po_number": "PO-GUJ-2026-7712",
                "currency": "INR",
                "invoice_type": "કર ભરતિયું / Tax Invoice",
                "place_of_supply": "Maharashtra (27)",
                "reverse_charge": "No",
            },
            "seller": {
                "name": "સૌરાષ્ટ્ર ટેક્સટાઇલ અને ડાયિંગ મિલ્સ પ્રા. લિ. (કાલ્પનિક)",
                "address": "પ્લોટ નં. ૨૪, જીઆઇડીસી ઇન્ડસ્ટ્રિયલ એસ્ટેટ\nપાંડેસરા, સુરત\nગુજરાત - ૩૯૪૨૨૧",
                "gstin": "24AAAFS0007G1Z4",
                "pan": "AAAFS0007G",
                "state": "ગુજરાત (Gujarat)",
                "state_code": "24",
                "email": "billing@saurashtra-fictional.example.in",
                "phone": "+91-90000-00401",
            },
            "buyer": {
                "name": "પશ્ચિમ એપેરલ એક્સપોર્ટ્સ લિમિટેડ (કાલ્પનિક)",
                "billing_address": "યુનિટ ૧૦૮, ટેક્સટાઇલ પાર્ક, ભિવંડી\nથાણે, મહારાષ્ટ્ર - ૪૨૧૩૦૨",
                "shipping_address": "યુનિટ ૧૦૮, ટેક્સટાઇલ પાર્ક, ભિવંડી\nથાણે, મહારાષ્ટ્ર - ૪૨૧૩૦૨",
                "gstin": "27AABFP0008H1Z6",
                "pan": "AABFP0008H",
                "state": "મહારાષ્ટ્ર (Maharashtra)",
                "state_code": "27",
                "email": "import@paschim-apparel.example.com",
                "phone": "+91-90000-00402",
            },
            "raw_items": [
                {"description": "પ્યોર કોટન કોમ્બ્ડ ફેબ્રિક રોલ (૬૦ ઇંચ પહોળાઈ, સફેદ)", "hsn_sac": "52082190", "quantity": 1200, "unit": "મીટર", "rate": "145.00", "discount": "2400.00", "tax_rate": 5},
                {"description": "પોલિએસ્ટર વિસ્કોઝ સુટિંગ કાપડ (નેવી બ્લુ)", "hsn_sac": "55151130", "quantity": 650, "unit": "મીટર", "rate": "210.00", "discount": "0.00", "tax_rate": 5},
                {"description": "ઇન્ડસ્ટ્રિયલ સિલાઈ થ્રેડ કોન (૪૦/૨, ૫૦૦૦ મીટર)", "hsn_sac": "54011000", "quantity": 150, "unit": "કોન", "rate": "180.00", "discount": "300.00", "tax_rate": 12},
                {"description": "પ્રિન્ટેડ રેયોન કુર્તી મટીરીયલ (ફ્લોરલ ડિઝાઇન)", "hsn_sac": "55161400", "quantity": 400, "unit": "મીટર", "rate": "165.00", "discount": "0.00", "tax_rate": 5},
                {"description": "વોવેન બ્રાન્ડ નેક લેબલ (કસ્ટમ એમ્બ્રોઇડરી)", "hsn_sac": "58071020", "quantity": 5000, "unit": "નંગ", "rate": "2.40", "discount": "0.00", "tax_rate": 12},
            ],
            "additional_information": {
                "bank_name": "સેમ્પલ ગુજરાત ટેસ્ટ બેંક",
                "account_number": "0000400400004004",
                "ifsc": "EXMP0004004",
                "upi_id": "saurashtra.test@exampleupi",
                "payment_terms": "ડિલિવરી પછી ૩૦ દિવસમાં ચુકવણી.",
                "notes": "આ માત્ર સોફ્ટવેર પરીક્ષણ માટેનું કાલ્પનિક ગુજરાતી ભરતિયું છે.",
                "authorized_signatory": "અધિકૃત સહી - સૌરાષ્ટ્ર ટેક્સટાઇલ (કાલ્પનિક)",
            },
            "expected_edge_cases": [
                "Genuine Gujarati Unicode script",
                "Inter-state supply (Gujarat 24 -> Maharashtra 27) with IGST",
                "Multiple tax rates (5% and 12%)",
                "Missing optional field (due_date: null)",
                "Freight / other charges included before round-off",
            ],
            "validation_notes": [
                "Inter-state IGST invoice (Gujarat 24 to Maharashtra 27).",
                "Rendered with Noto Sans Gujarati.",
            ],
        },

        # INV-05: English + Hindi Scanned Invoice (2 pages, image-only 300 DPI)
        {
            "document_id": "INV-05",
            "filename": "INV-05_english_hindi_scanned.pdf",
            "language": ["English", "Hindi"],
            "document_type": "scanned",
            "expected_pages": 2,
            "tax_mode": "CGST_SGST",
            "apply_round_off": True,
            "other_charges": "0.00",
            "amount_words_languages": ["hi", "en"],
            "invoice_metadata": {
                "invoice_number": "SCN-HI/2026/0501",
                "invoice_date": "21/11/2026",
                "due_date": "21/12/2026",
                "po_number": "PO-DEL-2026-9012",
                "currency": "INR",
                "invoice_type": "कर चालान / Tax Invoice",
                "place_of_supply": "Delhi (07)",
                "reverse_charge": "No",
            },
            "seller": {
                "name": "इंद्रप्रस्थ इलेक्ट्रिकल एंड केबल्स प्रा. लि. (काल्पनिक)",
                "address": "बी-44, ओखला इंडस्ट्रियल एस्टेट फेज़-1\nनई दिल्ली - 110020",
                "gstin": "07AAAFI0009J1Z7",
                "pan": "AAAFI0009J",
                "state": "दिल्ली (Delhi)",
                "state_code": "07",
                "email": "sales@indraprastha-fictional.example.in",
                "phone": "+91-90000-00501",
            },
            "buyer": {
                "name": "राजधानी बिल्डर्स एवं इन्फ्रास्ट्रक्चर लि. (काल्पनिक)",
                "billing_address": "तीसरा तल, नेहरू प्लेस कमर्शियल कॉम्प्लेक्स\nनई दिल्ली - 110019",
                "shipping_address": "साइट कार्यालय, द्वारका सेक्टर 21\nनई दिल्ली - 110077",
                "gstin": "07AABFR0010K1Z5",
                "pan": "AABFR0010K",
                "state": "दिल्ली (Delhi)",
                "state_code": "07",
                "email": "procure@rajdhani-infra.example.com",
                "phone": "+91-90000-00502",
            },
            "raw_items": [
                {"description": "एफआरएलएस कॉपर इलेक्ट्रिकल वायर 2.5 वर्ग मिमी (90 मीटर कॉइल)", "hsn_sac": "85444999", "quantity": 30, "unit": "कॉइल", "rate": "2150.00", "discount": "500.00", "tax_rate": 18},
                {"description": "एमसीबी डिस्ट्रीब्यूशन बोर्ड 12-वे डबल डोर मेटल बॉडी", "hsn_sac": "85371000", "quantity": 10, "unit": "नग", "rate": "1890.00", "discount": "0.00", "tax_rate": 18},
                {"description": "एलईडी हाई-बे औद्योगिक लाइट 150 वॉट IP65 वाटरप्रूफ", "hsn_sac": "94054200", "quantity": 16, "unit": "नग", "rate": "3400.00", "discount": "400.00", "tax_rate": 18},
                {"description": "पीवीसी कंड्यूट पाइप 25 मिमी हैवी गेज (3 मीटर लंबाई)", "hsn_sac": "39172390", "quantity": 120, "unit": "नग", "rate": "115.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "सैंपल दिल्ली टेस्ट बैंक",
                "account_number": "0000500500005005",
                "ifsc": "EXMP0005005",
                "upi_id": "indraprastha@exampleupi",
                "payment_terms": "30 दिनों के भीतर चेक या एनईएफटी द्वारा भुगतान।",
                "notes": "स्कैन किया गया काल्पनिक चालान - केवल OCR परीक्षण हेतु।",
                "authorized_signatory": "अधिकृत हस्ताक्षरकर्ता - इंद्रप्रस्थ इलेक्ट्रिकल्स (काल्पनिक)",
            },
            "expected_edge_cases": [
                "300 DPI scanned image-only PDF with zero selectable text",
                "Moderate scan artifacts (slight skew, paper grain, contrast)",
                "Bilingual English + Hindi OCR test",
                "Multiline Hindi addresses",
            ],
            "validation_notes": [
                "Programmatically verified to have zero selectable text.",
                "Rendered at 300 DPI with moderate scan noise while preserving legibility.",
            ],
        },

        # INV-06: English + Marathi Scanned Invoice (2 pages, image-only 300 DPI)
        {
            "document_id": "INV-06",
            "filename": "INV-06_english_marathi_scanned.pdf",
            "language": ["English", "Marathi"],
            "document_type": "scanned",
            "expected_pages": 2,
            "tax_mode": "CGST_SGST",
            "apply_round_off": True,
            "other_charges": "250.00",
            "amount_words_languages": ["mr", "en"],
            "invoice_metadata": {
                "invoice_number": "SCN-MR/2026/0608",
                "invoice_date": "22/11/2026",
                "due_date": "07/12/2026",
                "po_number": "PO-PUNE-2026-6640",
                "currency": "INR",
                "invoice_type": "कर बीजक / Tax Invoice",
                "place_of_supply": "Maharashtra (27)",
                "reverse_charge": "No",
            },
            "seller": {
                "name": "सह्याद्री वैद्यकीय व प्रयोगशाळा उपकरणे प्रा. लि. (काल्पनिक)",
                "address": "दुकान क्र. ५, टिळक रोड कमर्शियल सेंटर\nसदाशिव पेठ, पुणे, महाराष्ट्र - ४११०३०",
                "gstin": "27AAAFS0011L1Z3",
                "pan": "AAAFS0011L",
                "state": "महाराष्ट्र (Maharashtra)",
                "state_code": "27",
                "email": "bil@sahyadri-med.example.in",
                "phone": "+91-90000-00601",
            },
            "buyer": {
                "name": "नवजीवन ग्रामीण रुग्णालय व संशोधन केंद्र (काल्पनिक)",
                "billing_address": "मुख्य इमारत, नगर रोड, अहमदनगर\nमहाराष्ट्र - ४१४००१",
                "shipping_address": "मुख्य इमारत, नगर रोड, अहमदनगर\nमहाराष्ट्र - ४१४००१",
                "gstin": "27AABFN0012M1Z1",
                "pan": "AABFN0012M",
                "state": "महाराष्ट्र (Maharashtra)",
                "state_code": "27",
                "email": "stores@navjeevan-hosp.example.org",
                "phone": "+91-90000-00602",
            },
            "raw_items": [
                {"description": "डिजिटल रक्तदाब तपासणी यंत्र (ऑटोमॅटिक आर्म कफसह)", "hsn_sac": "90189099", "quantity": 12, "unit": "नग", "rate": "2450.00", "discount": "300.00", "tax_rate": 12},
                {"description": "स्टेनलेस स्टील सर्जिकल इन्स्ट्रुमेंट ट्रे (झाकणासह)", "hsn_sac": "90189029", "quantity": 20, "unit": "नग", "rate": "850.00", "discount": "0.00", "tax_rate": 12},
                {"description": "प्रयोगशाळा काचेची चाचणी नळी संच (१०० नग प्रति बॉक्स)", "hsn_sac": "70179090", "quantity": 15, "unit": "बॉक्स", "rate": "640.00", "discount": "0.00", "tax_rate": 18},
                {"description": "सॅनिटायझेशन अल्कोहोल वाइप्स (२०० वाइप्सचा कॅनिस्टर)", "hsn_sac": "38089400", "quantity": 40, "unit": "डबा", "rate": "320.00", "discount": "200.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "सॅम्पल पुणे टेस्ट बँक",
                "account_number": "0000600600006006",
                "ifsc": "EXMP0006006",
                "upi_id": None,
                "payment_terms": "माल मिळाल्यापासून १५ दिवसांत देयक पूर्ण करावे.",
                "notes": "हे स्कॅन केलेले काल्पनिक मराठी कर बीजक केवळ OCR चाचणीसाठी आहे.",
                "authorized_signatory": "अधिकृत स्वाक्षरी - सह्याद्री वैद्यकीय उपकरणे (काल्पनिक)",
            },
            "expected_edge_cases": [
                "300 DPI scanned image-only PDF with zero selectable text",
                "Marathi + English OCR challenge",
                "Multiple tax rates (12% and 18%)",
                "Other charges (packaging/handling) + round-off",
            ],
            "validation_notes": [
                "Programmatically verified to have zero selectable text.",
                "Natural Marathi labels and descriptions preserved at 300 DPI.",
            ],
        },

        # INV-07: Multilingual Hybrid Invoice (5 pages: EN, HI, GU; mixed digital + scanned)
        {
            "document_id": "INV-07",
            "filename": "INV-07_multilingual_hybrid.pdf",
            "language": ["English", "Hindi", "Gujarati"],
            "document_type": "hybrid",
            "expected_pages": 5,
            "tax_mode": "CGST_SGST",
            "apply_round_off": True,
            "other_charges": "600.00",
            "amount_words_languages": ["en", "hi"],
            "invoice_metadata": {
                "invoice_number": "HYB/2026-27/0707",
                "invoice_date": "24-Nov-2026",
                "due_date": "24-Dec-2026",
                "po_number": "PO-HYB-2026-4407",
                "currency": "INR",
                "invoice_type": "Tax Invoice (Multilingual Hybrid)",
                "place_of_supply": "Gujarat (24)",
                "reverse_charge": "No",
            },
            "seller": {
                "name": "Narmada Industrial Logistics & Engineering Pvt. Ltd. (Fictional)",
                "address": "Plot 88, GIDC Ankleshwar Industrial Estate\nBharuch District, Gujarat - 393002",
                "gstin": "24AAAFN0013N1Z8",
                "pan": "AAAFN0013N",
                "state": "Gujarat",
                "state_code": "24",
                "email": "dispatch@narmada-fictional.example.com",
                "phone": "+91-90000-00701",
            },
            "buyer": {
                "name": "Vapi Chemical & Packaging Solutions LLP (Fictional)",
                "billing_address": "Shed 19, Phase III, GIDC Vapi\nValsad, Gujarat - 396195",
                "shipping_address": "Warehouse 4, NH-48 Service Road, Vapi\nValsad, Gujarat - 396191",
                "gstin": "24AABFV0014P1Z2",
                "pan": "AABFV0014P",
                "state": "Gujarat",
                "state_code": "24",
                "email": "ap@vapi-chem.example.in",
                "phone": "+91-90000-00702",
            },
            "raw_items": [
                # Page 2 (Digital items 1-3)
                {"description": "Heavy Duty Centrifugal Chemical Transfer Pump (SS-316)\n3 HP Flameproof Motor, 2800 RPM", "hsn_sac": "84137099", "quantity": 2, "unit": "NOS", "rate": "28500.00", "discount": "1000.00", "tax_rate": 18},
                {"description": "PTFE Lined Butterfly Valve DN100 PN16\nWith Gear Operator & Mounting Flange", "hsn_sac": "84818030", "quantity": 6, "unit": "NOS", "rate": "5400.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Digital Mass Flow Meter 2-Inch Flange End\n4-20mA Output with LCD Totalizer", "hsn_sac": "90261010", "quantity": 2, "unit": "NOS", "rate": "19200.00", "discount": "400.00", "tax_rate": 18},
                # Page 3 (Scanned Hindi items 4-6)
                {"description": "रासायनिक भंडारण एचडीपीई टैंक (क्षमता 5000 लीटर)\nयूवी प्रतिरोधी एवं फूड-ग्रेड प्रमाणित", "hsn_sac": "39251000", "quantity": 2, "unit": "नग", "rate": "32000.00", "discount": "1000.00", "tax_rate": 18},
                {"description": "सुरक्षा रबर दस्ताने एवं रासायनिक रोधी एप्रन सेट\nऔद्योगिक सुरक्षा मानक के अनुरूप", "hsn_sac": "40151900", "quantity": 25, "unit": "सेट", "rate": "480.00", "discount": "0.00", "tax_rate": 12},
                {"description": "स्टेनलेस स्टील प्रेशर गेज (0 से 16 बार, ग्लिसरीन युक्त)", "hsn_sac": "90262000", "quantity": 10, "unit": "नग", "rate": "1150.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Western Test Bank",
                "account_number": "0000700700007007",
                "ifsc": "EXMP0007007",
                "upi_id": "narmada.test@exampleupi",
                "payment_terms": "50% advance with PO, balance 50% within 30 days of delivery.",
                "notes": "ગુજરાતી નોંધ (Scanned Page 5): માલની ડિલિવરી પહેલાં ગુણવત્તા તપાસ ફરજિયાત છે. આ માત્ર સોફ્ટવેર પરીક્ષણ માટેનું કાલ્પનિક બિલ છે.",
                "authorized_signatory": "અધિકૃત સહી / Authorized Signatory - Narmada Industrial (Fictional)",
            },
            "expected_edge_cases": [
                "Hybrid PDF: Pages 1, 2, 4 contain selectable digital text; Pages 3, 5 are 300 DPI scanned images",
                "Three languages (English, Hindi, Gujarati) in a single document",
                "Mixed date format (DD-MMM-YYYY)",
                "Line-item table split across digital Page 2 and scanned Hindi Page 3",
            ],
            "validation_notes": [
                "Page 1: Digital English header & seller/buyer.",
                "Page 2: Digital line items (items 1-3).",
                "Page 3: Scanned image-only Hindi line items (items 4-6).",
                "Page 4: Digital tax summary & bank details.",
                "Page 5: Scanned image-only Gujarati notes & authorized signatory.",
            ],
        },

        # INV-08: Complex Multipage Invoice (5 pages, digital, 14 items, landscape + rotated)
        {
            "document_id": "INV-08",
            "filename": "INV-08_complex_multipage.pdf",
            "language": ["English"],
            "document_type": "digital",
            "expected_pages": 5,
            "tax_mode": "CGST_SGST",
            "apply_round_off": True,
            "other_charges": "18.00",  # Deliberately 18.00 (same numeric value as 18% GST rate!)
            "amount_words_languages": ["en"],
            "invoice_metadata": {
                "invoice_number": "CMP/2026-27/0808",
                "invoice_date": "2026-11-25",         # ISO date format
                "due_date": "25-Dec-2026",            # DD-MMM-YYYY format
                "po_number": "PO-2026-11-25-0808",
                "po_date": "25/11/2026",              # DD/MM/YYYY format (same date, 3rd format!)
                "currency": "INR",
                "invoice_type": "Tax Invoice (Consolidated Multi-Rate)",
                "place_of_supply": "Maharashtra (27)",
                "reverse_charge": "No",
            },
            "seller": {
                "name": "Bharatvarsha Integrated Enterprise Infrastructure & Precision Automation Solutions Private Limited (Fictional)",
                "address": "Tower A, 14th Floor, Corporate Knowledge Park\nBaner-Pashan Link Road, Pune\nMaharashtra - 411045",
                "gstin": "27AAAFB0015Q1Z9",
                "pan": "AAAFB0015Q",
                "state": "Maharashtra",
                "state_code": "27",
                "email": "enterprise.billing@bharatvarsha-fictional.example.com",
                "phone": "+91-90000-00801",
            },
            "buyer": {
                "name": "Western Corridor Smart Manufacturing & Supply Chain Consortium Limited (Fictional)",
                "billing_address": "Plot 101-104, Talegaon Industrial Mega Park\nMaval Taluka, Pune, Maharashtra - 410507",
                "shipping_address": "Dock 7, Automated Assembly Hub, Ranjangaon MIDC\nShirur Taluka, Pune, Maharashtra - 412220",
                "gstin": "27AABFW0016R1Z4",
                "pan": "AABFW0016R",
                "state": "Maharashtra",
                "state_code": "27",
                "email": "ap.desk@western-corridor.example.in",
                "phone": "+91-90000-00802",
            },
            "raw_items": [
                {"description": "Industrial IoT Edge Gateway Dual-Ethernet\nIncludes DIN rail mount, 24V power adapter & Modbus RTU/TCP firmware", "hsn_sac": "85176290", "quantity": 27, "unit": "NOS", "rate": "8450.00", "discount": "1200.00", "tax_rate": 18},
                {"description": "3-Phase Smart Energy Sub-Meter Class 0.5S\nRS-485 communication port with CT input", "hsn_sac": "90283010", "quantity": 18, "unit": "NOS", "rate": "3600.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Thermal Barcode & QR Label Printer 300 DPI\nUSB + LAN + Serial interface", "hsn_sac": "84433290", "quantity": 5, "unit": "NOS", "rate": "16500.00", "discount": "750.00", "tax_rate": 18},
                {"description": "Direct Thermal Adhesive Labels 100x150mm (Roll of 1000)", "hsn_sac": "48211020", "quantity": 50, "unit": "ROLL", "rate": "420.00", "discount": "0.00", "tax_rate": 12},
                {"description": "Cat6A Shielded Industrial Patch Cord 5m (LSZH Jacket)", "hsn_sac": "85444299", "quantity": 60, "unit": "NOS", "rate": "385.00", "discount": "300.00", "tax_rate": 18},
                {"description": "42U Server Rack Enclosure 800x1000mm Perforated Door\nWith dual fan tray and 12-socket PDU", "hsn_sac": "85371000", "quantity": 2, "unit": "NOS", "rate": "44000.00", "discount": "2000.00", "tax_rate": 18},
                {"description": "Online Double-Conversion UPS 10 kVA with External Battery Bank", "hsn_sac": "85044090", "quantity": 1, "unit": "SET", "rate": "115000.00", "discount": "5000.00", "tax_rate": 28},
                {"description": "Safety Helmet ABS Ventilated with Ratchet Adjustment (Yellow)", "hsn_sac": "65061090", "quantity": 40, "unit": "NOS", "rate": "290.00", "discount": "0.00", "tax_rate": 5},
                {"description": "High-Visibility Reflective Safety Vest (EN ISO 20471)", "hsn_sac": "62113300", "quantity": 40, "unit": "NOS", "rate": "210.00", "discount": "0.00", "tax_rate": 5},
                {"description": "Annual Preventive Maintenance & Calibration Service\nOn-site quarterly visits for 4 quarters", "hsn_sac": "998719", "quantity": 1, "unit": "YEAR", "rate": "36000.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Cloud Telemetry Ingestion License (100 Devices / 12 Months)", "hsn_sac": "997331", "quantity": 1, "unit": "LIC", "rate": "24000.00", "discount": "0.00", "tax_rate": 18},
                {"description": "ESD Anti-Static Workstation Mat 900x600mm with Grounding Cord", "hsn_sac": "40169990", "quantity": 12, "unit": "NOS", "rate": "1150.00", "discount": "0.00", "tax_rate": 18},
                {"description": "Heavy-Duty Steel Tool Trolley 7-Drawer Lockable", "hsn_sac": "94032090", "quantity": 3, "unit": "NOS", "rate": "18500.00", "discount": "500.00", "tax_rate": 18},
                {"description": "Industrial Air Purifier HEPA-13 Filter Replacement Cartridge", "hsn_sac": "84213990", "quantity": 8, "unit": "NOS", "rate": "2750.00", "discount": "0.00", "tax_rate": 18},
            ],
            "additional_information": {
                "bank_name": "Example Corporate Clearing Bank",
                "account_number": "0000800800008008",
                "ifsc": "EXMP0008008",
                "upi_id": "bharatvarsha.test@exampleupi",
                "payment_terms": "45 days net from invoice date. Mention Invoice CMP/2026-27/0808 on remittance advice.",
                "notes": "Complex multipage stress-test invoice with 14 line items, 3 tax slabs (5%, 12%, 18%, 28%), landscape page 3, rotated page 4, repeated GSTIN/invoice numbers, and semantic value collisions.",
                "authorized_signatory": "Authorized Signatory - Bharatvarsha Integrated (Fictional)",
            },
            "expected_edge_cases": [
                "14 line items spanning multiple pages",
                "Multiple tax rates (5%, 12%, 18%, 28%) in one invoice",
                "Long company names and multiline technical descriptions",
                "Repeated GSTIN in header, page footers, and tax declaration",
                "Repeated invoice number in running headers/footers and payment terms",
                "Multiple date formats (YYYY-MM-DD, DD-MMM-YYYY, DD/MM/YYYY)",
                "One A4 landscape page (Page 3)",
                "One 90-degree rotated page (Page 4)",
                "Repeated values with different semantic meanings: '27' is Maharashtra state code AND Item 1 quantity; '18.00' is GST rate (18%) AND Other Charges (Rs. 18.00)",
                "Values close to page boundaries in footer",
                "Different font sizes (7.5pt legal footer to 18pt header)",
            ],
            "validation_notes": [
                "Page 3 is A4 landscape for wide multi-column tax table.",
                "Page 4 is rotated 90 degrees clockwise via pypdf.",
                "Deliberate semantic collisions ('27' and '18.00') documented for disambiguation testing.",
            ],
        },
    ]


# ---------------------------------------------------------------------------
# HTML / CSS Builders (WeasyPrint with Noto Sans / Devanagari / Gujarati)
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
.header-box {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    border-bottom: 2px solid #1e3a8a;
    padding-bottom: 8px;
    margin-bottom: 10px;
}
.title { font-size: 16pt; font-weight: 700; color: #1e3a8a; margin: 0; }
.subtitle { font-size: 8.5pt; color: #475569; margin-top: 2px; }
.badge {
    background: #eef2ff;
    border: 1px solid #c7d2fe;
    color: #1e3a8a;
    padding: 4px 8px;
    font-size: 8pt;
    font-weight: 700;
    border-radius: 3px;
}
.grid-2 {
    display: flex;
    gap: 10px;
    margin-bottom: 10px;
}
.card {
    flex: 1;
    border: 1px solid #cbd5e1;
    border-radius: 3px;
    padding: 7px 9px;
    background: #ffffff;
}
.card-title {
    font-size: 8.5pt;
    font-weight: 700;
    color: #1e3a8a;
    border-bottom: 1px solid #e2e8f0;
    padding-bottom: 3px;
    margin-bottom: 5px;
    text-transform: uppercase;
}
.kv-row { margin-bottom: 2px; font-size: 8.8pt; }
.kv-label { font-weight: 700; color: #334155; }
table {
    width: 100%;
    border-collapse: collapse;
    margin-top: 6px;
    margin-bottom: 10px;
    font-size: 8.2pt;
}
th {
    background: #1e3a8a;
    color: #ffffff;
    font-weight: 700;
    text-align: left;
    padding: 5px 5px;
    border: 1px solid #1e3a8a;
}
td {
    padding: 5px 5px;
    border: 1px solid #cbd5e1;
    vertical-align: top;
}
tr:nth-child(even) td { background: #f8fafc; }
.num { text-align: right; white-space: nowrap; }
.center { text-align: center; }
.summary-wrap {
    display: flex;
    gap: 12px;
    margin-top: 8px;
    page-break-inside: avoid;
}
.summary-left { flex: 1.25; }
.summary-right { flex: 1; }
.totals-table td { padding: 4px 7px; font-size: 8.8pt; }
.grand-row td {
    background: #eff6ff !important;
    font-weight: 700;
    font-size: 10pt;
    color: #1e3a8a;
    border-top: 2px solid #1e3a8a;
}
.words-box {
    border: 1px solid #cbd5e1;
    background: #f8fafc;
    padding: 7px 9px;
    margin-bottom: 8px;
    font-size: 8.8pt;
}
.sign-box {
    border: 1px solid #cbd5e1;
    padding: 8px 10px;
    margin-top: 8px;
    text-align: right;
    min-height: 62px;
    page-break-inside: avoid;
}
.page-break { page-break-before: always; }
.landscape-section { page: landscape_page; }
.small-note { font-size: 7.5pt; color: #475569; }
"""


LABELS = {
    "en": {
        "seller": "Seller Details",
        "buyer": "Buyer Details",
        "billing": "Billing Address",
        "shipping": "Shipping Address",
        "inv_no": "Invoice No.",
        "inv_date": "Invoice Date",
        "due_date": "Due Date",
        "po_no": "PO Number",
        "pos": "Place of Supply",
        "rcm": "Reverse Charge",
        "gstin": "GSTIN",
        "pan": "PAN",
        "email": "Email",
        "phone": "Phone",
        "sr": "#",
        "desc": "Item Description",
        "hsn": "HSN/SAC",
        "qty": "Qty",
        "unit": "Unit",
        "rate": "Rate (₹)",
        "disc": "Disc. (₹)",
        "taxable": "Taxable (₹)",
        "gst_pct": "GST %",
        "cgst": "CGST (₹)",
        "sgst": "SGST (₹)",
        "igst": "IGST (₹)",
        "total": "Total (₹)",
        "subtotal": "Gross Subtotal",
        "tot_taxable": "Total Taxable Value",
        "tot_cgst": "CGST Total",
        "tot_sgst": "SGST Total",
        "tot_igst": "IGST Total",
        "other": "Other Charges",
        "round": "Round Off",
        "grand": "Grand Total (INR)",
        "words": "Amount in Words",
        "bank": "Bank & Payment Details",
        "terms": "Payment Terms & Notes",
        "sign": "Authorized Signatory",
    },
    "hi": {
        "seller": "विक्रेता विवरण (Seller)",
        "buyer": "क्रेता विवरण (Buyer)",
        "billing": "देयक पता (Billing)",
        "shipping": "वितरण पता (Shipping)",
        "inv_no": "चालान संख्या (Invoice No.)",
        "inv_date": "चालान दिनांक (Date)",
        "due_date": "देय तिथि (Due Date)",
        "po_no": "क्रय आदेश संख्या (PO No.)",
        "pos": "आपूर्ति स्थान (Place of Supply)",
        "rcm": "रिवर्स चार्ज (RCM)",
        "gstin": "जीएसटीआईएन (GSTIN)",
        "pan": "पैन (PAN)",
        "email": "ईमेल",
        "phone": "दूरभाष",
        "sr": "क्र.",
        "desc": "विवरण (Description)",
        "hsn": "HSN/SAC",
        "qty": "मात्रा",
        "unit": "इकाई",
        "rate": "दर (₹)",
        "disc": "छूट (₹)",
        "taxable": "करयोग्य मूल्य (₹)",
        "gst_pct": "कर %",
        "cgst": "CGST (₹)",
        "sgst": "SGST (₹)",
        "igst": "IGST (₹)",
        "total": "कुल राशि (₹)",
        "subtotal": "सकल उप-योग (Subtotal)",
        "tot_taxable": "कुल करयोग्य मूल्य",
        "tot_cgst": "कुल सीजीएसटी (CGST)",
        "tot_sgst": "कुल एसजीएसटी (SGST)",
        "tot_igst": "कुल आईजीएसटी (IGST)",
        "other": "अन्य शुल्क (Other Charges)",
        "round": "पूर्णांकन (Round Off)",
        "grand": "महायोग (Grand Total)",
        "words": "शब्दों में राशि (Amount in Words)",
        "bank": "बैंक विवरण (Bank Details)",
        "terms": "भुगतान की शर्तें एवं टिप्पणी",
        "sign": "अधिकृत हस्ताक्षरकर्ता",
    },
    "mr": {
        "seller": "विक्रेता तपशील (Seller)",
        "buyer": "खरेदीदार तपशील (Buyer)",
        "billing": "देयक पत्ता (Billing)",
        "shipping": "माल पाठवण्याचा पत्ता (Shipping)",
        "inv_no": "बीजक क्रमांक (Invoice No.)",
        "inv_date": "बीजक दिनांक (Date)",
        "due_date": "देय दिनांक (Due Date)",
        "po_no": "खरेदी आदेश क्रमांक (PO No.)",
        "pos": "पुरवठ्याचे ठिकाण (Place of Supply)",
        "rcm": "रिव्हर्स चार्ज (RCM)",
        "gstin": "जीएसटीआयएन (GSTIN)",
        "pan": "पॅन (PAN)",
        "email": "ईमेल",
        "phone": "दूरध्वनी",
        "sr": "अ.क्र.",
        "desc": "मालाचा तपशील (Description)",
        "hsn": "HSN/SAC",
        "qty": "नग",
        "unit": "एकक",
        "rate": "दर (₹)",
        "disc": "सवलत (₹)",
        "taxable": "करपात्र मूल्य (₹)",
        "gst_pct": "कर %",
        "cgst": "CGST (₹)",
        "sgst": "SGST (₹)",
        "igst": "IGST (₹)",
        "total": "एकूण रक्कम (₹)",
        "subtotal": "एकूण उपबेरीज (Subtotal)",
        "tot_taxable": "एकूण करपात्र मूल्य",
        "tot_cgst": "एकूण सीजीएसटी (CGST)",
        "tot_sgst": "एकूण एसजीएसटी (SGST)",
        "tot_igst": "एकूण आयजीएसटी (IGST)",
        "other": "इतर शुल्क (Other Charges)",
        "round": "राउंड ऑफ (Round Off)",
        "grand": "एकूण देय रक्कम (Grand Total)",
        "words": "अक्षरी रक्कम (Amount in Words)",
        "bank": "बँक तपशील (Bank Details)",
        "terms": "देयकाच्या अटी व सूचना",
        "sign": "अधिकृत स्वाक्षरी",
    },
    "gu": {
        "seller": "વેચનારની વિગતો (Seller)",
        "buyer": "ખરીદનારની વિગતો (Buyer)",
        "billing": "બિલિંગ સરનામું (Billing)",
        "shipping": "ડિલિવરી સરનામું (Shipping)",
        "inv_no": "ભરતિયા નંબર (Invoice No.)",
        "inv_date": "ભરતિયા તારીખ (Date)",
        "due_date": "ચૂકવણી તારીખ (Due Date)",
        "po_no": "ખરીદ ઓર્ડર નંબર (PO No.)",
        "pos": "પુરવઠાનું સ્થળ (Place of Supply)",
        "rcm": "રિવર્સ ચાર્જ (RCM)",
        "gstin": "જીએસટીઆઈએન (GSTIN)",
        "pan": "પાન (PAN)",
        "email": "ઈમેલ",
        "phone": "ફોન",
        "sr": "ક્રમ",
        "desc": "માલની વિગત (Description)",
        "hsn": "HSN/SAC",
        "qty": "જથ્થો",
        "unit": "એકમ",
        "rate": "ભાવ (₹)",
        "disc": "વળતર (₹)",
        "taxable": "કરપાત્ર રકમ (₹)",
        "gst_pct": "કર %",
        "cgst": "CGST (₹)",
        "sgst": "SGST (₹)",
        "igst": "IGST (₹)",
        "total": "કુલ રકમ (₹)",
        "subtotal": "કુલ પેટા-સરવાળો",
        "tot_taxable": "કુલ કરપાત્ર રકમ",
        "tot_cgst": "કુલ CGST",
        "tot_sgst": "કુલ SGST",
        "tot_igst": "કુલ IGST",
        "other": "અન્ય ખર્ચ (Other Charges)",
        "round": "રાઉન્ડ ઓફ (Round Off)",
        "grand": "મહાયોગ (Grand Total)",
        "words": "શબ્દોમાં રકમ (Amount in Words)",
        "bank": "બેંક વિગતો (Bank Details)",
        "terms": "ચૂકવણીની શરતો અને નોંધ",
        "sign": "અધિકૃત સહી",
    },
}


def nl2br(s: Optional[str]) -> str:
    return (s or "").replace("\n", "<br/>")


def render_items_table(items: List[Dict[str, Any]], tax_mode: str, lbl: Dict[str, str]) -> str:
    is_igst = tax_mode == "IGST"
    tax_cols = f"<th class='num'>{lbl['igst']}</th>" if is_igst else f"<th class='num'>{lbl['cgst']}</th><th class='num'>{lbl['sgst']}</th>"
    rows = []
    for it in items:
        tax_cells = (
            f"<td class='num'>{indian_comma(d2(it['igst']))}</td>"
            if is_igst
            else f"<td class='num'>{indian_comma(d2(it['cgst']))}</td><td class='num'>{indian_comma(d2(it['sgst']))}</td>"
        )
        rows.append(
            f"<tr>"
            f"<td class='center'>{it['sr_no']}</td>"
            f"<td>{nl2br(it['description'])}</td>"
            f"<td class='center'>{it['hsn_sac']}</td>"
            f"<td class='num'>{it['quantity']}</td>"
            f"<td class='center'>{it['unit']}</td>"
            f"<td class='num'>{indian_comma(d2(it['rate']))}</td>"
            f"<td class='num'>{indian_comma(d2(it['discount']))}</td>"
            f"<td class='num'>{indian_comma(d2(it['taxable_value']))}</td>"
            f"<td class='center'>{it['tax_rate']:.0f}%</td>"
            f"{tax_cells}"
            f"<td class='num'><b>{indian_comma(d2(it['total_amount']))}</b></td>"
            f"</tr>"
        )
    return (
        f"<table><thead><tr>"
        f"<th class='center'>{lbl['sr']}</th>"
        f"<th>{lbl['desc']}</th>"
        f"<th class='center'>{lbl['hsn']}</th>"
        f"<th class='num'>{lbl['qty']}</th>"
        f"<th class='center'>{lbl['unit']}</th>"
        f"<th class='num'>{lbl['rate']}</th>"
        f"<th class='num'>{lbl['disc']}</th>"
        f"<th class='num'>{lbl['taxable']}</th>"
        f"<th class='center'>{lbl['gst_pct']}</th>"
        f"{tax_cols}"
        f"<th class='num'>{lbl['total']}</th>"
        f"</tr></thead><tbody>{''.join(rows)}</tbody></table>"
    )


def render_header_and_parties(spec: Dict[str, Any], lbl: Dict[str, str]) -> str:
    m = spec["invoice_metadata"]
    s = spec["seller"]
    b = spec["buyer"]
    due_html = f"<div class='kv-row'><span class='kv-label'>{lbl['due_date']}:</span> {m['due_date']}</div>" if m.get("due_date") else ""
    pan_b_html = f"<div class='kv-row'><span class='kv-label'>{lbl['pan']}:</span> {b['pan']}</div>" if b.get("pan") else ""
    return f"""
    <div class='header-box'>
      <div>
        <div class='title'>{m['invoice_type']}</div>
        <div class='subtitle'>{s['name']}</div>
      </div>
      <div style='text-align:right;'>
        <div class='badge'>{lbl['inv_no']}: {m['invoice_number']}</div>
        <div class='kv-row' style='margin-top:4px;'><span class='kv-label'>{lbl['inv_date']}:</span> {m['invoice_date']}</div>
        {due_html}
      </div>
    </div>
    <div class='grid-2'>
      <div class='card'>
        <div class='card-title'>{lbl['seller']}</div>
        <div class='kv-row'><b>{s['name']}</b></div>
        <div class='kv-row'>{nl2br(s['address'])}</div>
        <div class='kv-row'><span class='kv-label'>{lbl['gstin']}:</span> {s['gstin']} &nbsp;|&nbsp; <span class='kv-label'>{lbl['pan']}:</span> {s['pan']}</div>
        <div class='kv-row'><span class='kv-label'>State:</span> {s['state']} ({s['state_code']})</div>
        <div class='kv-row'><span class='kv-label'>{lbl['email']}:</span> {s['email']} | <span class='kv-label'>{lbl['phone']}:</span> {s['phone']}</div>
      </div>
      <div class='card'>
        <div class='card-title'>Invoice Metadata</div>
        <div class='kv-row'><span class='kv-label'>{lbl['inv_no']}:</span> {m['invoice_number']}</div>
        <div class='kv-row'><span class='kv-label'>{lbl['inv_date']}:</span> {m['invoice_date']}</div>
        <div class='kv-row'><span class='kv-label'>{lbl['po_no']}:</span> {m['po_number']}</div>
        <div class='kv-row'><span class='kv-label'>{lbl['pos']}:</span> {m['place_of_supply']}</div>
        <div class='kv-row'><span class='kv-label'>{lbl['rcm']}:</span> {m['reverse_charge']}</div>
        <div class='kv-row'><span class='kv-label'>Currency:</span> {m['currency']}</div>
      </div>
    </div>
    <div class='grid-2'>
      <div class='card'>
        <div class='card-title'>{lbl['buyer']} ({lbl['billing']})</div>
        <div class='kv-row'><b>{b['name']}</b></div>
        <div class='kv-row'>{nl2br(b['billing_address'])}</div>
        <div class='kv-row'><span class='kv-label'>{lbl['gstin']}:</span> {b['gstin']}</div>
        {pan_b_html}
        <div class='kv-row'><span class='kv-label'>State:</span> {b['state']} ({b['state_code']})</div>
        <div class='kv-row'><span class='kv-label'>{lbl['email']}:</span> {b['email']} | <span class='kv-label'>{lbl['phone']}:</span> {b['phone']}</div>
      </div>
      <div class='card'>
        <div class='card-title'>{lbl['shipping']}</div>
        <div class='kv-row'><b>{b['name']}</b></div>
        <div class='kv-row'>{nl2br(b['shipping_address'])}</div>
        <div class='kv-row'><span class='kv-label'>{lbl['pos']}:</span> {m['place_of_supply']}</div>
      </div>
    </div>
    """


def render_summary_and_footer(spec: Dict[str, Any], fin: Dict[str, Any], lbl: Dict[str, str]) -> str:
    t = fin["totals"]
    tx = fin["tax_details"]
    ai = spec["additional_information"]
    is_igst = tx["tax_mode"] == "IGST"
    tax_rows = (
        f"<tr><td>{lbl['tot_igst']}</td><td class='num'>{indian_comma(d2(tx['igst_total']))}</td></tr>"
        if is_igst
        else f"<tr><td>{lbl['tot_cgst']}</td><td class='num'>{indian_comma(d2(tx['cgst_total']))}</td></tr>"
             f"<tr><td>{lbl['tot_sgst']}</td><td class='num'>{indian_comma(d2(tx['sgst_total']))}</td></tr>"
    )
    other_row = f"<tr><td>{lbl['other']}</td><td class='num'>{indian_comma(d2(t['other_charges']))}</td></tr>" if t["other_charges"] else ""
    round_row = f"<tr><td>{lbl['round']}</td><td class='num'>{indian_comma(d2(t['round_off']))}</td></tr>" if t["round_off"] is not None else ""
    words_lines = "<br/>".join(f"<b>{k.upper()}:</b> {v}" for k, v in t["amount_in_words"].items())
    upi_line = f"<div class='kv-row'><span class='kv-label'>UPI ID:</span> {ai['upi_id']}</div>" if ai.get("upi_id") else ""

    return f"""
    <div class='summary-wrap'>
      <div class='summary-left'>
        <div class='words-box'>
          <div class='kv-label'>{lbl['words']}:</div>
          <div>{words_lines}</div>
        </div>
        <div class='card'>
          <div class='card-title'>{lbl['bank']}</div>
          <div class='kv-row'><span class='kv-label'>Bank:</span> {ai['bank_name']}</div>
          <div class='kv-row'><span class='kv-label'>A/C No.:</span> {ai['account_number']}</div>
          <div class='kv-row'><span class='kv-label'>IFSC:</span> {ai['ifsc']}</div>
          {upi_line}
        </div>
      </div>
      <div class='summary-right'>
        <table class='totals-table' style='margin-top:0;'>
          <tr><td>{lbl['subtotal']}</td><td class='num'>{indian_comma(d2(t['subtotal']))}</td></tr>
          <tr><td>{lbl['tot_taxable']}</td><td class='num'>{indian_comma(d2(t['total_taxable_value']))}</td></tr>
          {tax_rows}
          {other_row}
          {round_row}
          <tr class='grand-row'><td>{lbl['grand']}</td><td class='num'>₹ {indian_comma(d2(t['grand_total']))}</td></tr>
        </table>
      </div>
    </div>
    <div class='grid-2' style='margin-top:8px; page-break-inside:avoid;'>
      <div class='card' style='flex:1.4;'>
        <div class='card-title'>{lbl['terms']}</div>
        <div class='kv-row'>{ai['payment_terms']}</div>
        <div class='kv-row small-note' style='margin-top:4px;'>{ai['notes']}</div>
      </div>
      <div class='sign-box' style='flex:1;'>
        <div class='small-note'>For {spec['seller']['name']}</div>
        <div style='margin-top:26px; font-weight:700; font-size:8.5pt;'>{ai['authorized_signatory']}</div>
        <div class='small-note'>{lbl['sign']}</div>
      </div>
    </div>
    """


def html_doc(body_html: str) -> str:
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{BASE_CSS}</style></head><body>{body_html}</body></html>"


# ---------------------------------------------------------------------------
# Specific Multi-Page Layout Builders
# ---------------------------------------------------------------------------

def build_standard_2page_html(spec: Dict[str, Any], fin: Dict[str, Any], lang_key: str) -> str:
    lbl = LABELS[lang_key]
    items = fin["line_items"]
    split = max(1, len(items) // 2)
    p1 = render_header_and_parties(spec, lbl) + render_items_table(items[:split], spec["tax_mode"], lbl)
    p2 = (
        f"<div class='small-note' style='margin-bottom:4px;'><b>{lbl['inv_no']}:</b> {spec['invoice_metadata']['invoice_number']} (Continued)</div>"
        + render_items_table(items[split:], spec["tax_mode"], lbl)
        + render_summary_and_footer(spec, fin, lbl)
    )
    return html_doc(p1 + "<div class='page-break'></div>" + p2)


def build_inv02_3page_html(spec: Dict[str, Any], fin: Dict[str, Any]) -> str:
    lbl = LABELS["hi"]
    items = fin["line_items"]
    p1 = render_header_and_parties(spec, lbl) + render_items_table(items[:2], spec["tax_mode"], lbl)
    p2 = (
        f"<div class='small-note' style='margin-bottom:4px;'><b>{lbl['inv_no']}:</b> {spec['invoice_metadata']['invoice_number']} (पृष्ठ 2 / Page 2)</div>"
        + render_items_table(items[2:], spec["tax_mode"], lbl)
    )
    p3 = (
        f"<div class='small-note' style='margin-bottom:6px;'><b>{lbl['inv_no']}:</b> {spec['invoice_metadata']['invoice_number']} — कर एवं भुगतान सारांश (Tax & Payment Summary)</div>"
        + render_summary_and_footer(spec, fin, lbl)
    )
    return html_doc(p1 + "<div class='page-break'></div>" + p2 + "<div class='page-break'></div>" + p3)


def build_inv08_5page_html(spec: Dict[str, Any], fin: Dict[str, Any]) -> str:
    lbl = LABELS["en"]
    items = fin["line_items"]
    m = spec["invoice_metadata"]
    s = spec["seller"]
    b = spec["buyer"]
    running_hdr = (
        f"<div style='display:flex; justify-content:space-between; border-bottom:1px solid #94a3b8; padding-bottom:4px; margin-bottom:6px; font-size:8pt;'>"
        f"<span><b>{s['name']}</b> | GSTIN: {s['gstin']}</span>"
        f"<span><b>Invoice:</b> {m['invoice_number']} | <b>PO:</b> {m['po_number']} (PO Date: {m['po_date']})</span>"
        f"</div>"
    )
    # Page 1: Header + Parties + Items 1-3
    p1 = render_header_and_parties(spec, lbl) + render_items_table(items[:3], spec["tax_mode"], lbl)
    # Page 2: Items 4-9
    p2 = running_hdr + render_items_table(items[3:9], spec["tax_mode"], lbl)
    # Page 3: Landscape page with Items 10-14 (wide table)
    p3 = (
        "<div class='landscape-section'>"
        + running_hdr
        + f"<div style='font-size:10pt; font-weight:700; color:#1e3a8a; margin-bottom:4px;'>Continuation Schedule — Line Items 10 to {len(items)} (Landscape View)</div>"
        + render_items_table(items[9:], spec["tax_mode"], lbl)
        + "</div>"
    )
    # Page 4: Rotated page (will be rotated 90 deg via pypdf) - Tax Rate Slab Summary
    slab_rows = ""
    for rate in [5, 12, 18, 28]:
        sub = [it for it in items if int(it["tax_rate"]) == rate]
        tv = sum(d2(it["taxable_value"]) for it in sub)
        cg = sum(d2(it["cgst"] or 0) for it in sub)
        sg = sum(d2(it["sgst"] or 0) for it in sub)
        tot = sum(d2(it["total_amount"]) for it in sub)
        slab_rows += (
            f"<tr><td class='center'>{rate}%</td><td class='center'>{len(sub)}</td>"
            f"<td class='num'>{indian_comma(tv)}</td><td class='num'>{indian_comma(cg)}</td>"
            f"<td class='num'>{indian_comma(sg)}</td><td class='num'><b>{indian_comma(tot)}</b></td></tr>"
        )
    p4 = (
        "<div class='page-break'></div>"
        + running_hdr
        + "<div style='font-size:11pt; font-weight:700; color:#1e3a8a; margin:8px 0;'>GST Slab-Wise Tax Reconciliation (Rotated Page)</div>"
        + f"<table><thead><tr><th class='center'>GST Slab</th><th class='center'>Line Items</th><th class='num'>Taxable Value (₹)</th>"
        + f"<th class='num'>CGST (₹)</th><th class='num'>SGST (₹)</th><th class='num'>Slab Total (₹)</th></tr></thead><tbody>{slab_rows}</tbody></table>"
        + f"<div class='card' style='margin-top:10px;'><div class='card-title'>Buyer & Seller Cross-Reference</div>"
        + f"<div class='kv-row'><b>Seller:</b> {s['name']} (GSTIN: {s['gstin']})</div>"
        + f"<div class='kv-row'><b>Buyer:</b> {b['name']} (GSTIN: {b['gstin']})</div>"
        + f"<div class='kv-row'><b>Invoice:</b> {m['invoice_number']} | <b>Invoice Date:</b> {m['invoice_date']} | <b>Due Date:</b> {m['due_date']}</div>"
        + "</div>"
    )
    # Page 5: Final Totals, Words, Bank, Terms, Signatory (with values near bottom boundary)
    p5 = (
        "<div class='page-break'></div>"
        + running_hdr
        + render_summary_and_footer(spec, fin, lbl)
        + f"<div style='margin-top:180px; border-top:1px dashed #94a3b8; padding-top:6px; font-size:7.5pt; color:#334155;'>"
        + f"<b>Boundary Verification Footer:</b> Invoice {m['invoice_number']} | Seller GSTIN: {s['gstin']} | Buyer GSTIN: {b['gstin']} | Grand Total: INR {indian_comma(d2(fin['totals']['grand_total']))}"
        + "</div>"
    )
    return html_doc(p1 + "<div class='page-break'></div>" + p2 + p3 + p4 + p5)


# ---------------------------------------------------------------------------
# Scanned Image Pipeline (300 DPI + Moderate Realistic Scan Effects)
# ---------------------------------------------------------------------------

def pdf_to_scanned_pdf(src_pdf: Path, dst_pdf: Path, seed_offset: int = 0) -> None:
    """Render PDF pages at 300 DPI, apply realistic moderate scan effects, save image-only PDF."""
    rng = np.random.default_rng(42 + seed_offset)
    with tempfile.TemporaryDirectory() as tmpdir:
        prefix = os.path.join(tmpdir, "page")
        subprocess.run(["pdftoppm", "-png", "-r", "300", str(src_pdf), prefix], check=True)
        pngs = sorted(Path(tmpdir).glob("page-*.png"))
        pil_pages: List[Image.Image] = []
        for i, p in enumerate(pngs):
            img = cv2.imread(str(p), cv2.IMREAD_COLOR)
            h, w = img.shape[:2]
            # Slight realistic skew (-0.45 to +0.45 degrees)
            angle = float(rng.uniform(-0.45, 0.45))
            M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
            rotated = cv2.warpAffine(img, M, (w, h), borderValue=(248, 248, 246))
            # Subtle paper grain / scanner noise
            noise = rng.normal(0, 4.5, rotated.shape).astype(np.int16)
            noisy = np.clip(rotated.astype(np.int16) + noise, 0, 255).astype(np.uint8)
            # Slight contrast/warmth adjustment
            pil_img = Image.fromarray(cv2.cvtColor(noisy, cv2.COLOR_BGR2RGB))
            pil_pages.append(pil_img)

        pil_pages[0].save(
            str(dst_pdf),
            "PDF",
            resolution=300.0,
            save_all=True,
            append_images=pil_pages[1:],
        )


# ---------------------------------------------------------------------------
# Bounding-Box Extraction for Digital Pages (pdfplumber)
# ---------------------------------------------------------------------------

def extract_field_locations(pdf_path: Path, spec: Dict[str, Any], fin: Dict[str, Any]) -> Dict[str, Any]:
    """Locate key field values on digital pages and record normalized [x0, y0, x1, y1] bboxes."""
    if spec["document_type"] == "scanned":
        return {"note": "Scanned image-only PDF; native text bounding boxes not applicable.", "fields": {}}

    targets = {
        "invoice_number": spec["invoice_metadata"]["invoice_number"],
        "invoice_date": spec["invoice_metadata"]["invoice_date"],
        "po_number": spec["invoice_metadata"]["po_number"],
        "seller_gstin": spec["seller"]["gstin"],
        "buyer_gstin": spec["buyer"]["gstin"],
        "seller_pan": spec["seller"]["pan"],
        "grand_total": indian_comma(d2(fin["totals"]["grand_total"])),
        "ifsc": spec["additional_information"]["ifsc"],
    }
    found: Dict[str, List[Dict[str, Any]]] = {k: [] for k in targets}

    with pdfplumber.open(str(pdf_path)) as pdf:
        for p_idx, page in enumerate(pdf.pages, start=1):
            words = page.extract_words() or []
            if not words:
                continue
            pw, ph = float(page.width), float(page.height)
            for w in words:
                txt = w["text"]
                for key, needle in targets.items():
                    if needle and needle in txt:
                        found[key].append({
                            "page": p_idx,
                            "bbox_normalized": [
                                round(w["x0"] / pw, 4),
                                round(w["top"] / ph, 4),
                                round(w["x1"] / pw, 4),
                                round(w["bottom"] / ph, 4),
                            ],
                        })
    return {"coordinate_system": "normalized_0_to_1_top_left", "fields": found}


# ---------------------------------------------------------------------------
# Main Generation Pipeline
# ---------------------------------------------------------------------------

def generate_all() -> None:
    INVOICES_DIR.mkdir(parents=True, exist_ok=True)
    GROUND_TRUTH_DIR.mkdir(parents=True, exist_ok=True)
    MANIFESTS_DIR.mkdir(parents=True, exist_ok=True)

    specs = get_invoice_specs()
    manifest_entries = []
    total_pages = 0

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)

        for idx, spec in enumerate(specs):
            doc_id = spec["document_id"]
            fin = compute_invoice_financials(spec)
            out_pdf = INVOICES_DIR / spec["filename"]

            if doc_id == "INV-01":
                html = build_standard_2page_html(spec, fin, "en")
                HTML(string=html).write_pdf(str(out_pdf))

            elif doc_id == "INV-02":
                html = build_inv02_3page_html(spec, fin)
                HTML(string=html).write_pdf(str(out_pdf))

            elif doc_id == "INV-03":
                html = build_standard_2page_html(spec, fin, "mr")
                HTML(string=html).write_pdf(str(out_pdf))

            elif doc_id == "INV-04":
                html = build_standard_2page_html(spec, fin, "gu")
                HTML(string=html).write_pdf(str(out_pdf))

            elif doc_id in ("INV-05", "INV-06"):
                lang_key = "hi" if doc_id == "INV-05" else "mr"
                html = build_standard_2page_html(spec, fin, lang_key)
                raw_pdf = tmp / f"{doc_id}_raw.pdf"
                HTML(string=html).write_pdf(str(raw_pdf))
                pdf_to_scanned_pdf(raw_pdf, out_pdf, seed_offset=idx)

            elif doc_id == "INV-07":
                # Build 5 distinct pages, rasterize pages 3 and 5 at 300 DPI, merge into hybrid PDF
                items = fin["line_items"]
                lbl_en = LABELS["en"]
                lbl_hi = LABELS["hi"]
                lbl_gu = LABELS["gu"]

                p1_html = html_doc(render_header_and_parties(spec, lbl_en))
                p2_html = html_doc(
                    f"<div class='small-note' style='margin-bottom:4px;'><b>Invoice:</b> {spec['invoice_metadata']['invoice_number']} — Digital Line Items (Page 2)</div>"
                    + render_items_table(items[:3], spec["tax_mode"], lbl_en)
                )
                p3_html = html_doc(
                    f"<div style='font-size:11pt; font-weight:700; color:#1e3a8a; margin-bottom:6px;'>अतिरिक्त वस्तु विवरण (Additional Hindi Line Items - Scanned Page 3)</div>"
                    + f"<div class='small-note' style='margin-bottom:6px;'>चालान संख्या: {spec['invoice_metadata']['invoice_number']}</div>"
                    + render_items_table(items[3:], spec["tax_mode"], lbl_hi)
                )
                p4_html = html_doc(
                    f"<div style='font-size:11pt; font-weight:700; color:#1e3a8a; margin-bottom:6px;'>Tax Summary & Bank Details (Digital Page 4)</div>"
                    + render_summary_and_footer(spec, fin, lbl_en)
                )
                p5_html = html_doc(
                    f"<div style='font-size:12pt; font-weight:700; color:#1e3a8a; margin-bottom:8px;'>{lbl_gu['terms']} &amp; {lbl_gu['sign']} (Scanned Page 5)</div>"
                    + f"<div class='card'><div class='card-title'>{lbl_gu['inv_no']}: {spec['invoice_metadata']['invoice_number']}</div>"
                    + f"<div class='kv-row'><b>{lbl_gu['seller']}:</b> {spec['seller']['name']}</div>"
                    + f"<div class='kv-row'><b>{lbl_gu['gstin']}:</b> {spec['seller']['gstin']}</div>"
                    + f"<div class='kv-row' style='margin-top:8px;'>{spec['additional_information']['notes']}</div>"
                    + f"<div class='kv-row' style='margin-top:6px;'><b>{lbl_gu['grand']}:</b> ₹ {indian_comma(d2(fin['totals']['grand_total']))}</div>"
                    + "</div>"
                    + f"<div class='sign-box' style='margin-top:24px;'><div style='margin-top:28px; font-weight:700;'>{spec['additional_information']['authorized_signatory']}</div></div>"
                )

                p_files = []
                for pi, ph in enumerate([p1_html, p2_html, p3_html, p4_html, p5_html], start=1):
                    raw_p = tmp / f"inv07_p{pi}.pdf"
                    HTML(string=ph).write_pdf(str(raw_p))
                    if pi in (3, 5):
                        scn_p = tmp / f"inv07_p{pi}_scn.pdf"
                        pdf_to_scanned_pdf(raw_p, scn_p, seed_offset=10 + pi)
                        p_files.append(scn_p)
                    else:
                        p_files.append(raw_p)

                writer = PdfWriter()
                for pf in p_files:
                    reader = PdfReader(str(pf))
                    for page in reader.pages:
                        writer.add_page(page)
                with open(out_pdf, "wb") as f:
                    writer.write(f)

            elif doc_id == "INV-08":
                html = build_inv08_5page_html(spec, fin)
                raw_pdf = tmp / "inv08_raw.pdf"
                HTML(string=html).write_pdf(str(raw_pdf))
                reader = PdfReader(str(raw_pdf))
                writer = PdfWriter()
                for p_i, page in enumerate(reader.pages):
                    if p_i == 3:  # Page 4 rotated 90 degrees clockwise
                        page.rotate(90)
                    writer.add_page(page)
                with open(out_pdf, "wb") as f:
                    writer.write(f)

            # Verify page count from generated PDF
            reader = PdfReader(str(out_pdf))
            actual_pages = len(reader.pages)
            total_pages += actual_pages

            # Build ground truth JSON directly from underlying data
            field_locs = extract_field_locations(out_pdf, spec, fin)
            gt_data = {
                "document_id": doc_id,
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
                "field_locations": field_locs,
            }
            gt_path = GROUND_TRUTH_DIR / f"{doc_id}.json"
            with open(gt_path, "w", encoding="utf-8") as f:
                json.dump(gt_data, f, indent=2, ensure_ascii=False)

            manifest_entries.append({
                "document_id": doc_id,
                "filename": f"invoices/{spec['filename']}",
                "document_type": spec["document_type"],
                "languages": spec["language"],
                "page_count": actual_pages,
                "expected_edge_cases": spec["expected_edge_cases"],
                "ground_truth_filename": f"ground_truth/{doc_id}.json",
                "validation_status": "generated",
            })

    manifest = {
        "dataset_version": "1.0.0",
        "disclaimer": "All companies, GSTINs, PANs, addresses, bank accounts, and contact details are 100% fictional and synthetic, intended exclusively for software testing.",
        "total_invoice_count": len(manifest_entries),
        "total_page_count": total_pages,
        "invoices": manifest_entries,
    }
    with open(MANIFESTS_DIR / "dataset_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    print(f"Generated {len(manifest_entries)} invoices totaling {total_pages} pages.")


if __name__ == "__main__":
    generate_all()
