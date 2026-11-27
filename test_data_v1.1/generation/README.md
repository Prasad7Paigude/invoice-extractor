# Dataset Generation Scripts

This directory contains the reproducible, deterministic generator for the `test_data/` synthetic GST invoice dataset.

- `generate_dataset.py`: Centralized fictional invoice data, `Decimal`-precision tax/total engine, WeasyPrint HTML-to-PDF renderer (using `Noto Sans`, `Noto Sans Devanagari`, `Noto Sans Gujarati`), 300 DPI OpenCV/Pillow scan simulator, `pypdf` hybrid/rotation assembler, and `pdfplumber` normalized bounding-box exporter.
- `requirements.txt`: Python package dependencies (no Gemini API or paid dependencies).

## Usage
```bash
python3 generation/generate_dataset.py
```
All outputs are written deterministically into `invoices/`, `ground_truth/`, and `manifests/dataset_manifest.json`.
