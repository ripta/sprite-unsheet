# SPRITE-004: OCR auto-resolution flips on a single noise hit

**Status:** draft
**Created:** 2026-05-06
**Updated:** 2026-05-06

## Dependencies

- SPRITE-001 (originating pipeline; this proposal patches the labels-mode
  resolution).
- SPRITE-002 (label-fraction detection misfire feeds spurious OCR
  inputs; either proposal alone partially mitigates the symptom but
  neither alone fixes it cleanly).

## Summary

`ocr.resolve_labels_mode("auto", ...)` resolves to `labels="on"` if **any
single cell** crosses `--ocr-min-confidence` (default 60). Empirically the
gopher fixtures, which have no labels, produce 4–5 spurious above-threshold
OCR hits per sheet (e.g., `"po"` @ 84, `"1"` @ 71, `"1ee"` @ 64,
`"1oes"` @ 65) when Tesseract is run against the bottom region of each
cell. Auto then flips the entire sheet to `labels="on"`, which generates
nonsense filenames for a handful of cells while leaving the majority as
`cell_r{r}c{c}.png` fallbacks.

## Motivation

This blocks Milestone 1.6 (golden-file tests) of Phase 1: the spec assumes
auto-resolution lands on `labels="off"` for the gopher fixtures, and
explicitly assigns `gopher-01.png` to the unlabeled code path. The
single-positive trigger is too sensitive: one false positive among 35
cells flips the whole sheet.

The defect is partially entangled with SPRITE-002 — a smaller, more
correctly-positioned label band would feed OCR less raw image area to
hallucinate against — but even with a correctly sized 22% bottom strip,
isolated cells with high-contrast curves can still land above threshold,
so this is a separate decision.

## Reproduction

```sh
uv run sprite-unsheet examples/gopher-01.png --rows 5 --cols 7 --out /tmp/g1
grep -B1 '"label_confidence":' /tmp/g1/manifest.json | head -20
```

Observed slugs and confidences (verified 2026-05-06):

| Cell | Slug | Confidence |
|------|------|------------|
| r0c1 | `1` | 71 |
| r0c2 | `po` | 84 |
| r1c4 | `1ee` | 64 |
| r2c4 | `1oes` | 65 |

All four are 1–4 character noise. The first three would fail any
"reasonable label" sniff test; the fourth is borderline.

## Root cause analysis

`src/sprite_unsheet/ocr.py:91-101`:

```python
any_above = False
for row, col, band in cells_with_label_band:
    text, conf = run_ocr(band)
    cache[(row, col)] = (text, conf)
    if conf >= min_confidence:
        any_above = True

if any_above:
    return "on", cache
return "off", None
```

Two design choices contribute:

1. **"Any cell above threshold" → labeled.** A single false positive
   flips the whole sheet. For sheets with 30+ cells, this fires often
   on textured content.
2. **No length / shape filter on the slug.** `sanitize_label` accepts
   any non-empty `[a-z0-9]+` match, including 1-character results and
   all-digit strings. SPRITE-001 §"Pipeline" treats sub-threshold
   confidence and empty-after-sanitize the same way (fall back to
   `cell_r{r}c{c}.png`), but does not consider very short slugs
   suspect.

A subtle compounding factor: SPRITE-002's broken label-fraction makes
the OCR strip ~2× larger than it should be on the gophers (47% vs. 22%),
giving Tesseract more raw pixels to find spurious shapes in. Fixing
SPRITE-002 reduces the noise floor but does not eliminate it — Tesseract
on PSM 7 will always sometimes find characters in image content.

## Design Decisions (Settled)

None yet.

## Design Decisions (Open)

### Auto-resolution trigger

**Candidates:**

1. **Require N cells above threshold (not just one).** Concrete proposals:
   `>= 3` cells, or `>= 10%` of cells, whichever is higher. Trades a
   single false positive (current state) for a small false negative
   risk on truly sparse-label sheets. The reference fixtures have either
   ~4 noise hits (gophers) or ~60 real labels (hyottoko) — wide gap;
   `>= max(3, 10%)` separates them cleanly.
2. **Raise the default `--ocr-min-confidence`.** Empirically `84` would
   still misclassify gopher-01 (the `"po"` hit is at 84). `>= 90`
   probably works for these fixtures but is brittle on legitimate sheets
   where Tesseract is conservative.
3. **Compute a confidence-weighted score across all cells.** E.g., mean
   confidence of cells above threshold; require the mean to exceed some
   higher floor like 80. More expressive but introduces another tunable.

### Slug shape filter

**Candidates:**

1. **Reject sanitized slugs shorter than `K` characters (e.g., 3).**
   Drops `"1"`, `"po"`, `"1ee"` immediately. Does not drop `"1oes"`,
   which is 4 chars. Combined with option 1 above, gopher-01 falls
   to 1 hit; below the proposed `>= 3` floor.
2. **Reject all-digit slugs.** Trades expressiveness — sheets with
   pure-numeric labels would break — for noise rejection. Probably
   not worth the loss.
3. **No slug shape filter; rely on confidence trigger only.** Simplest;
   works only if option 1 in the previous question is taken.

### Should `--labels=off` filenames still benefit from cleanup?

When `--labels` resolves to `off`, no slug appears in the manifest. But
SPRITE-001's `cell_r{r}c{c}.png` fallback is reserved for "labeled sheet,
this cell's OCR failed" — distinct from `r{r}c{c}.png` for "unlabeled
sheet". The current behavior is consistent. Just calling out that
fixing SPRITE-004 should preserve this distinction; nothing changes
about the off-path.

## Milestones

To be defined once decisions are settled. Likely shape:

1. Implement chosen auto-resolution trigger and slug shape filter.
2. Add unit tests covering the new threshold semantics.
3. Re-run reference fixtures, verify auto resolves to `off` for both
   gophers and `on` for hyottoko.
4. Resume Milestone 1.6.

## Decision Log

- 2026-05-06: Proposal created in `draft` status, surfaced during
  Milestone 1.6 attempt to verify that `gopher-01.png` auto-resolves to
  `labels=off`.

## References

- SPRITE-001 §"Label mode" — the original auto-resolution design.
- SPRITE-002 — companion defect; partially upstream of this one but
  not a complete fix on its own.
- `src/sprite_unsheet/ocr.py:70-101` — the `resolve_labels_mode`
  implementation.
- `src/sprite_unsheet/ocr.py:58-67` — `sanitize_label` (no length floor).
- `spec/phases/phase-1-sprite-unsheet-cli.md` Milestone 1.6 — the
  blocked work that surfaced this.
