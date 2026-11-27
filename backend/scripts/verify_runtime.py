"""Fail the container build if OCR/PDF/API runtime dependencies are missing."""

from __future__ import annotations

import importlib
import os
import subprocess

REQUIRED_LANGUAGES = {
    "eng", "hin", "ben", "tam", "tel", "mar", "guj", "urd", "pan", "kan",
    "mal", "deu", "fra", "spa", "ita", "por", "rus", "ara", "chi_sim",
    "jpn", "kor",
}


def main() -> None:
    for module in ("fastapi", "uvicorn", "pymupdf", "pytesseract", "PIL", "google.genai"):
        importlib.import_module(module)

    version = subprocess.run(
        ["tesseract", "--version"], capture_output=True, text=True, check=True
    ).stdout.splitlines()[0]
    listing = subprocess.run(
        ["tesseract", "--list-langs"], capture_output=True, text=True, check=True
    ).stdout
    available = {line.strip() for line in listing.splitlines() if line.strip()}
    missing = sorted(REQUIRED_LANGUAGES - available)
    if missing:
        raise SystemExit(f"Missing Tesseract languages: {', '.join(missing)}")
    print(f"runtime verified: {version}; languages={len(available)}; tessdata={os.environ.get('TESSDATA_PREFIX', 'default')}")


if __name__ == "__main__":
    main()
