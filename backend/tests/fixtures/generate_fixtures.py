"""Builders for synthetic PDF fixtures used by Phase 1 tests.

All names, identifiers, and amounts are fictional. No real invoice data is used.
"""

from __future__ import annotations

import io
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont

FIXTURES_DIR = Path(__file__).resolve().parent

# Known placement used by coordinate assertions.
MARKER_TEXT = "MARKERWORD"
MARKER_ORIGIN = (72.0, 100.0)


def _write_lines(page: pymupdf.Page, lines: list[str], *, x: float = 60.0, y: float = 80.0,
                 size: float = 11.0) -> None:
    for line in lines:
        page.insert_text((x, y), line, fontsize=size, fontname="helv")
        y += size + 9


def build_five_page_invoice(path: Path | None = None) -> Path:
    """Create a five-page digital invoice distributed across multiple pages."""
    target = path or FIXTURES_DIR / "synthetic_invoice_5_pages.pdf"
    doc = pymupdf.open()

    page = doc.new_page(width=595, height=842)
    _write_lines(page, [
        "SHARMA TRADERS PRIVATE LIMITED",
        "12, MG Road, Bengaluru, Karnataka 560001",
        "GSTIN: 29ABCDE1234F1Z5",
        "PAN: ABCDE1234F",
        "",
        "BILL TO: VERMA INDUSTRIES LIMITED",
        "45, Industrial Area, Pune, Maharashtra 411001",
        "GSTIN: 27FGHIJ5678K1Z0",
        "",
        "Invoice No: INV/2026/0042",
        "Invoice Date: 14/11/2026",
        "Place of Supply: Karnataka (29)",
    ])
    page.insert_text(MARKER_ORIGIN, MARKER_TEXT, fontsize=20, fontname="helv")

    page = doc.new_page(width=595, height=842)
    _write_lines(page, [
        "INVOICE INV/2026/0042 - LINE ITEMS (PAGE 2)",
        "Item                 HSN    Qty   Rate     Taxable   CGST    SGST    Total",
        "Widget A             8471   10    100.00   1000.00   90.00   90.00   1180.00",
        "Widget B             8471    5    200.00   1000.00   90.00   90.00   1180.00",
        "Service Charge       9982    2    500.00   1000.00   90.00   90.00   1180.00",
        "Seller GSTIN: 29ABCDE1234F1Z5",
    ])

    page = doc.new_page(width=595, height=842)
    _write_lines(page, [
        "INVOICE INV/2026/0042 - CONTINUATION (PAGE 3)",
        "Item                 HSN    Qty   Rate     Taxable   CGST    SGST    Total",
        "Widget C             8471    4    150.00    600.00   54.00   54.00    708.00",
        "Support Retainer     9982    1   2000.00   2000.00  180.00  180.00   2360.00",
        "Buyer GSTIN: 27FGHIJ5678K1Z0",
    ])

    page = doc.new_page(width=595, height=842)
    _write_lines(page, [
        "TAX CALCULATION SUMMARY - INV/2026/0042",
        "Taxable Value                 5600.00",
        "CGST @ 9%                     504.00",
        "SGST @ 9%                     504.00",
        "IGST @ 18%                      0.00",
        "Cess                            0.00",
        "Total Tax                    1008.00",
        "Place of Supply: Karnataka (29)",
    ])

    page = doc.new_page(width=595, height=842)
    _write_lines(page, [
        "INVOICE SUMMARY - INV/2026/0042",
        "Subtotal                      5600.00",
        "Total Tax                    1008.00",
        "Grand Total                  6608.00",
        "Amount in words: Six Thousand Six Hundred Eight Rupees Only",
        "Payment Terms: Net 30 days",
        "Seller GSTIN: 29ABCDE1234F1Z5",
        "Buyer GSTIN: 27FGHIJ5678K1Z0",
    ])

    doc.save(str(target))
    doc.close()
    return target


def build_invalid_pdf(path: Path | None = None) -> Path:
    """Create a small file that is definitively not a PDF."""
    target = path or FIXTURES_DIR / "invalid_not_pdf.bin"
    target.write_bytes(b"%PDF-1.4\nthis payload is not a valid PDF document\n")
    return target


def build_corrupted_pdf(path: Path | None = None) -> Path:
    """Create a file with a valid signature but unusable PDF structure."""
    target = path or FIXTURES_DIR / "corrupted.pdf"
    # PyMuPDF repairs many malformed PDFs; these bytes carry a valid signature
    # but an unusable structure and are reliably rejected on open.
    target.write_bytes(b"%PDF-1.4\n" + bytes(range(256)) * 4)
    return target


def build_zero_page_pdf(path: Path | None = None) -> Path:
    """Create a zero-page PDF (fallback to a minimal hand-written structure)."""
    target = path or FIXTURES_DIR / "zero_page.pdf"
    doc = pymupdf.open()
    try:
        doc.save(str(target))
    except Exception:
        target.write_bytes(
            b"%PDF-1.4\n"
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n"
            b"trailer\n<< /Root 1 0 R >>\n%%EOF\n"
        )
    finally:
        doc.close()
    return target


def build_password_pdf(path: Path | None = None) -> Path:
    """Create an AES-encrypted PDF requiring a user password."""
    target = path or FIXTURES_DIR / "password_protected.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 100), "PROTECTED DOCUMENT", fontsize=14, fontname="helv")
    doc.save(
        str(target),
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="fixture-owner",
        user_pw="fixture-user",
        permissions=pymupdf.PDF_PERM_ACCESSIBILITY,
    )
    doc.close()
    return target


def build_no_text_pdf(path: Path | None = None) -> Path:
    """Create an image-only PDF with no visible text (no OCR-recognizable content)."""
    target = path or FIXTURES_DIR / "no_native_text.pdf"
    # A blank image avoids Tesseract hallucinating tokens from decorative shapes.
    image = Image.new("RGB", (900, 1200), "white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=buffer.getvalue())
    doc.save(str(target))
    doc.close()
    return target


def build_rotated_pdf(rotation: int = 90, path: Path | None = None) -> Path:
    """Create a page with known text and a non-zero rotation."""
    target = path or FIXTURES_DIR / f"rotated_{rotation}.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text(MARKER_ORIGIN, MARKER_TEXT, fontsize=20, fontname="helv")
    page.set_rotation(rotation)
    doc.save(str(target))
    doc.close()
    return target


FIXTURE_DPI = 300
DEVANAGARI_FONT = r"C:\Windows\Fonts\Nirmala.ttc"
LATIN_FONT = r"C:\Windows\Fonts\arial.ttf"


def _render_png(page: pymupdf.Page) -> bytes:
    """Render a page (respecting rotation) to compact JPEG bytes.

    JPEG keeps scanned fixtures well below the configured 20 MB upload limit.
    """
    scale = FIXTURE_DPI / 72.0
    pixmap = page.get_pixmap(
        matrix=pymupdf.Matrix(scale, scale),
        colorspace=pymupdf.csRGB,
        alpha=False,
    )
    return pixmap.tobytes("jpeg", jpg_quality=85)


def _image_only_page(png: bytes, width: float, height: float) -> pymupdf.Document:
    """Create a one-page PDF containing only an image (no text layer)."""
    doc = pymupdf.open()
    page = doc.new_page(width=width, height=height)
    page.insert_image(page.rect, stream=png)
    return doc


def _digital_invoice_page(text_lines: list[str], width: float = 595, height: float = 842) -> pymupdf.Page:
    doc = pymupdf.open()
    page = doc.new_page(width=width, height=height)
    _write_lines(page, text_lines, size=18)
    return page


def build_scanned_invoice(path: Path | None = None) -> Path:
    """A true image-only scanned invoice (no selectable text)."""
    target = path or FIXTURES_DIR / "scanned_invoice.pdf"
    source = _digital_invoice_page([
        "SHARMA TRADERS PRIVATE LIMITED",
        "GSTIN: 29ABCDE1234F1Z5",
        "Invoice No: INV/2026/SCAN",
        "Grand Total 6608.00",
    ])
    doc = _image_only_page(_render_png(source), 595, 842)
    doc.save(str(target))
    doc.close()
    return target


def build_hybrid_pdf(path: Path | None = None) -> Path:
    """Digital, scanned, digital pages in that order."""
    target = path or FIXTURES_DIR / "hybrid_invoice.pdf"
    doc = pymupdf.open()

    first = doc.new_page(width=595, height=842)
    _write_lines(first, [
        "DIGITAL PAGE ONE",
        "Invoice No: INV/2026/HYB1",
        "Seller GSTIN 29ABCDE1234F1Z5",
    ], size=18)

    scanned_source = _digital_invoice_page([
        "SCANNED PAGE TWO",
        "Invoice No: INV/2026/HYB2",
        "Buyer GSTIN 27FGHIJ5678K1Z0",
    ])
    png = _render_png(scanned_source)
    second = doc.new_page(width=595, height=842)
    second.insert_image(second.rect, stream=png)

    third = doc.new_page(width=595, height=842)
    _write_lines(third, [
        "DIGITAL PAGE THREE",
        "Invoice No: INV/2026/HYB3",
        "Grand Total 6608.00",
    ], size=18)

    doc.save(str(target))
    doc.close()
    return target


def build_rotated_scanned_pdf(rotation: int = 90, path: Path | None = None) -> Path:
    """A scanned page whose PDF /Rotate is 90 but whose visible text is horizontal.

    The source portrait image is rotated counter-clockwise before embedding into a
    landscape page with /Rotate 90, so the visible rendering reads normally. This
    exercises OCR coordinate normalization on a genuinely rotated page.
    """
    target = path or FIXTURES_DIR / f"scanned_rotated_{rotation}.pdf"
    source = pymupdf.open()
    source_page = source.new_page(width=595, height=842)
    source_page.insert_text(MARKER_ORIGIN, MARKER_TEXT, fontsize=22, fontname="helv")
    image = Image.open(io.BytesIO(_render_png(source_page)))
    visible_image = image.rotate(rotation, expand=True)
    buffer = io.BytesIO()
    visible_image.save(buffer, format="JPEG", quality=85)

    doc = pymupdf.open()
    page = doc.new_page(width=842, height=595)
    page.insert_image(page.rect, stream=buffer.getvalue())
    page.set_rotation(rotation)
    doc.save(str(target))
    doc.close()
    source.close()
    return target


def build_different_size_scanned_pdf(path: Path | None = None) -> Path:
    """A scanned page whose dimensions differ from A4 (400 x 600 points)."""
    target = path or FIXTURES_DIR / "scanned_custom_size.pdf"
    source = pymupdf.open()
    page = source.new_page(width=400, height=600)
    page.insert_text((40, 80), MARKER_TEXT, fontsize=22, fontname="helv")
    png = _render_png(page)
    doc = _image_only_page(png, 400, 600)
    doc.save(str(target))
    doc.close()
    source.close()
    return target


def build_short_native_pdf(path: Path | None = None) -> Path:
    """A page with a little native text and no image; must not be OCR'd."""
    target = path or FIXTURES_DIR / "short_native.pdf"
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 100), "SHORT INV", fontsize=18, fontname="helv")
    doc.save(str(target))
    doc.close()
    return target


def build_blank_pdf(path: Path | None = None) -> Path:
    """A genuinely blank page with neither text nor images."""
    target = path or FIXTURES_DIR / "blank_page.pdf"
    doc = pymupdf.open()
    doc.new_page(width=595, height=842)
    doc.save(str(target))
    doc.close()
    return target


MULTILINGUAL_CASES: dict[str, tuple[str, str]] = {
    "eng": ("INV-ENG-42 Bill 100.00", LATIN_FONT),
    "hin": ("नमस्ते INV-HIN-42", DEVANAGARI_FONT),
    "mar": ("महाराष्ट्र INV-MAR-42", DEVANAGARI_FONT),
    "deu": ("Muster Rechnung INV-DEU-42", LATIN_FONT),
    "ara": ("فاتورة INV-ARA-42", LATIN_FONT),
    "mixed": ("GSTIN 29ABCDE1234F1Z5 INV-MIX-42", DEVANAGARI_FONT),
}


def build_multilingual_pdf(key: str, path: Path | None = None) -> Path:
    """A rendered image page containing real script text plus a distinctive ASCII token."""
    text, font_path = MULTILINGUAL_CASES[key]
    target = path or FIXTURES_DIR / f"multilingual_{key}.pdf"
    image = Image.new("RGB", (1600, 400), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 150), text, fill="black", font=ImageFont.truetype(font_path, 54))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    doc = pymupdf.open()
    page = doc.new_page(width=800, height=200)
    page.insert_image(page.rect, stream=buffer.getvalue())
    doc.save(str(target))
    doc.close()
    return target


def generate_all() -> list[Path]:
    """Generate every fixture and return their paths."""
    generated = [
        build_five_page_invoice(),
        build_invalid_pdf(),
        build_corrupted_pdf(),
        build_zero_page_pdf(),
        build_password_pdf(),
        build_no_text_pdf(),
        build_rotated_pdf(90),
        build_scanned_invoice(),
        build_hybrid_pdf(),
        build_rotated_scanned_pdf(90),
        build_different_size_scanned_pdf(),
        build_short_native_pdf(),
        build_blank_pdf(),
    ]
    for key in MULTILINGUAL_CASES:
        generated.append(build_multilingual_pdf(key))
    return generated


if __name__ == "__main__":
    for generated in generate_all():
        print(generated.name)
