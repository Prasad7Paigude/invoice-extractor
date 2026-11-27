# Extraction Quality Backlog (Phase 3 baseline)

**Status: OPEN.** These are unresolved Phase 3 extraction defects. Phase 4 establishes
source grounding and evidence; it does **not** fix these items and must not be treated
as a fix. A dedicated remediation task is required before claiming real-world readiness.

## A. Line-item row accuracy — OPEN

**Baseline (held-out, Phase 3):**
- INV-05: 0/4 exact rows
- INV-07: 0/6 exact rows
- INV-08: 9/14 exact rows
- Overall: 9/24 = 37.5% exact rows

**Likely cause:** row association across page boundaries, scanned/hybrid OCR noise,
and cross-row numeric association. Exact row requires every non-null expected field
to match.

**Proposed remediation:** improve row reconstruction from word geometry, add scanned
and hybrid line-item coverage, and evaluate per-field accuracy separately from
complete-row accuracy.

**Validation method:** rerun the documented line-item metrics on the unchanged split;
report per-document row-exact and field-exact counts.

**Status:** unresolved; Phase 4 grounding can expose which fields are mis-associated.

## B. Invoice-level field accuracy — OPEN

**Baseline:** 97/134 = 72.39% present-field exact match (held-out).

**Recurring mismatches:** `invoice_type`, `tax_mode`, addresses, `amount_in_words`,
`notes`, `payment_terms`, `authorized_signatory`. INV-05 additionally mismatched
seller/buyer GSTIN and PAN under OCR noise.

**Likely cause:** long free-text normalization differences and OCR degradation;
not yet established for each field.

**Proposed remediation:** investigate using development documents only (INV-01, 02,
03, 04, 06, 09); define explicit normalization rules where justified; do not use
held-out ground truth for prompt tuning.

**Validation method:** field-level exact-match counts with explicit denominators.

**Status:** unresolved.

## C. Missing-field evaluation mismatch — OPEN (evaluator defect)

**Baseline:** 9/12 = 75% missing-field detection. All three apparent errors were
`totals.total_tax`, a field required by the application schema but absent from the
ground-truth representation. Excluding that schema-inapplicable field gives 9/9 = 100%.

**Required distinction:**
1. Expected-null fields (GT explicitly null).
2. Fields absent from the GT schema (not evaluable).
3. Expected-present fields incorrectly extracted as null (real errors).

**Proposed remediation:** correct the evaluator denominator so schema-absent fields
are excluded from missing-field accuracy; report the three categories separately.

**Validation method:** rerun `backend/scripts/evaluate_heldout.py` after the evaluator
fix and show the three categories. Do not change the extraction prompt to compensate
for an evaluator bug.

**Status:** unresolved (reported in Phase 3; no prompt change made).

## D. Monetary extraction — PRESERVED BASELINE

**Baseline:** 120/120 = 100% exact monetary-field match (held-out).

**Status:** preserved baseline. Future changes must not regress this; report monetary
exact-match counts in every subsequent evaluation.

## E. Quality remediation policy

- No broad Phase 3 prompt tuning during Phase 4.
- Phase 4 produces grounding evidence to help diagnose these issues.
- Held-out documents (INV-05, INV-07, INV-08) are for final evaluation only; their
  ground truth must not be used to tune matching thresholds or prompts.
- A dedicated follow-up remediation task is required before claiming reliable
  real-world readiness.

## Phase 4 note

Phase 4 added source grounding and ran `backend/scripts/evaluate_grounding.py`.
No matching thresholds were tuned from held-out ground truth, and the extraction
prompt/model/schema were not changed. All Phase 3 issues above remain **OPEN**.
Grounding evidence (statuses, pages, boxes) is now available to help diagnose
them in the dedicated remediation task.
