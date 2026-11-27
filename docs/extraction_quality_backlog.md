# Extraction Quality Backlog

## Original Phase 3 baseline (historical, preserved)

- Line-item field exact: 194/216 = 89.81%.
- Complete-row exact: 9/24 = 37.5% (INV-05 0/4, INV-07 0/6, INV-08 9/14).
- Invoice-field present exact: 97/134 = 72.39%.
- Missing-field detection: 9/12 = 75% (all three apparent errors were
  `totals.total_tax`, schema-absent in ground truth).
- Monetary exact: 120/120 = 100%.

## Final implementation versions (frozen before held-out validation)

- Prompt: `invoice-extraction-v2` (OCR uncertainty markers + field-specific
  guidance). A candidate v3 with explicit column separators and extra currency
  guidance was evaluated on development data and **rejected** because INV-03
  lost 4 monetary fields; it was reverted before held-out validation.
- Evaluator: `evaluator-v2` (raw + field-specific normalized metrics, three
  annotation states read from raw JSON).
- Identifier service: evidence-based low-confidence OCR identifier handling.

---

## A. Line-item row accuracy — PARTIALLY FIXED

**Root cause:** confirmed evaluator whitespace mismatch on multi-line
descriptions (ground truth contains `\n`, prediction uses spaces), plus
model-dependent scanned/multilingual description and unit errors. Cross-row
numeric swaps were not supported by evidence.

**Change:** evaluator v2 field-specific normalization; prompt v2 table/column,
multi-line and repeated-header guidance.

**Regression tests:** `tests/test_evaluation.py` (newline vs space, repeated
whitespace, raw vs normalized row exact) and `tests/test_quality_remediation.py`.

**Development evaluation:** field exact 204/234 → 209/234 (87.18% → 89.32%);
row exact 8/26 → 12/26 (30.77% → 46.15%) with the v2 prompt. (An earlier v2
run measured 213/234 and 12/26; model variance accounts for the difference.)

**Held-out result (final, frozen):** raw field exact 196/216 = 90.74%;
normalized field exact 205/216 = 94.91%; raw row exact 9/24 = 37.5%;
normalized row exact 17/24 = 70.83%.

**Status:** PARTIALLY FIXED. Raw complete-row accuracy is unchanged; much of
the apparent row failure is evaluator normalization, but scanned/hybrid
description and unit errors remain unresolved.

## B. Invoice-level field accuracy — PARTIALLY FIXED

**Root cause:** prompt under-specification for `invoice_type`, `tax_mode`,
`amount_in_words`, and long free-text fields; Unicode/zero-width characters and
OCR noise in scanned documents; some ground-truth fields (`pre_rounding_total`)
may not be printed but remain annotated.

**Change:** prompt v2 explicit field guidance; evaluator v2 Unicode/whitespace
normalization for free text only; conservative identifier service.

**Regression tests:** `tests/test_quality_remediation.py`,
`tests/test_evaluation.py`.

**Development evaluation:** raw invoice-field exact 185/259 → 212/259
(71.43% → 81.85%); normalized 192/259 → 220/259 (74.13% → 84.94%);
expected-present-null 20 → 4.

**Held-out result:** raw 107/134 = 79.85% (baseline 72.39%); normalized
110/134 = 82.09%. Remaining mismatches are concentrated in Indic/Gujarati
free text, `invoice_type` short forms, and long signatory text.

**Status:** PARTIALLY FIXED.

## C. Missing-field evaluation mismatch — VERIFIED FIXED

**Root cause:** confirmed. `totals.total_tax` is absent from every GT `totals`
object (it exists under `tax_details`), but Pydantic materialized it as `None`,
so the evaluator treated a prediction as a false missing-field result.

**Change:** evaluator v2 reads raw GT keys and classifies `present`,
`explicit_null`, and `schema_absent`; schema-absent fields are excluded from
denominators and reported separately.

**Regression tests:** three-state tests in `tests/test_evaluation.py`.

**Development evaluation:** missing-field detection 26/26 = 100%.

**Held-out result:** 9/9 = 100% (explicit-null denominator only);
195 schema-absent fields excluded; `expected_present_null` = 0.

**Status:** VERIFIED FIXED.

## D. Monetary extraction — VERIFIED BASELINE PRESERVED

**Held-out result:** 120/120 = 100% raw and normalized.
**Development result:** 130/130 = 100% with the final v2 prompt.
**Status:** VERIFIED FIXED / preserved. The rejected v3 prompt had regressed
this to 126/130 on development and was reverted.

## E. OCR uncertainty and identifiers — PARTIALLY FIXED

**Root cause:** confirmed. INV-05 OCR produced `O7AAAFION091Z7` (confidence
0.08) and `AAAFIOO09)` (0.45); prompt v1 omitted confidence, and rule 5
correctly preserved printed text, so corrupted tokens were copied verbatim.

**Change:** prompt v2 emits categorical OCR markers derived from confidence
(not calibrated probabilities); identifier service corrects only when a
format-valid variant is found verbatim in native or high-confidence source
tokens, and preserves the original token otherwise. No new response field.

**Regression tests:** high/low/missing confidence, native text, ambiguous
evidence, format-valid but unverified tokens, original-token preservation.

**Held-out result:** INV-05 invoice-field exact 25/44 → 29/44. GSTIN/PAN still
mismatch where no independent evidence exists — intentionally preserved.

**Status:** PARTIALLY FIXED.

## F. Remediation policy

- All tuning used development documents only.
- Held-out documents were sealed until code/prompt were frozen; final
  validation was run once and is reported, not used for further changes.
- A prompt v3 candidate was rejected using development evidence and reverted.
- Remaining defects require a new independent evaluation set before any claim
  of further improvement.

## Reliability remediation note

A later engineering remediation added non-blocking PDF/OCR processing, bounded
upload concurrency, a Tesseract timeout and a per-upload OCR page cap. It did
not change prompts, model, schemas, extraction logic or evaluation
denominators, so none of the extraction-quality issues above are claimed fixed.
