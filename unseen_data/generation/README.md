# Dataset v2.0 Generation Scripts

Run from `test_data/v2.0/`:
```bash
python3 generation/generate_dataset.py
```
Generates all 12 PDFs (`INV-10`–`INV-21`), 12 ground-truth JSONs, and `manifests/dataset_manifest.json` deterministically using `Decimal` arithmetic, WeasyPrint (`Noto Sans`, `Noto Sans Devanagari`, `Noto Sans Gujarati`), OpenCV/Pillow (300 DPI scan simulation), `pypdf`, and `pdfplumber`.
