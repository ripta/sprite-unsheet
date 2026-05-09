# SPRITE-004: OCR auto-resolution flips on a single noise hit

**Status:** implemented
**Created:** 2026-05-06
**Updated:** 2026-05-08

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

### Auto-resolution trigger

**Question:** How should `--labels=auto` decide between `on` and `off`?
The current code flips to `on` if any single cell crosses
`--ocr-min-confidence`, which fires on isolated noise hits.

**Decision:** Adopt a count-based floor. Replace the single-positive
trigger with `count_above_threshold >= max(3, ceil(0.10 * N_cells))`,
where `count_above_threshold` is the number of cells whose OCR
confidence meets `--ocr-min-confidence` *and* whose sanitized slug
survives the shape filter (see next decision), and `N_cells` is the
total number of cells on the sheet.

**Rationale:** The fixture data shows a wide gap between labeled and
unlabeled sheets — ~4 raw hits on the gophers vs. ~60 on hyottoko —
and the slug shape filter trims the gopher count to 2 before the
floor check. With those inputs, `>= max(3, 10%)` cleanly puts the
gophers below the floor (2 < 3) and hyottoko well above it (60 >= 6).
The fixed minimum of 3 protects small labeled sheets where 10% would
round down to 1; the 10% fraction protects large sheets from a few
clustered noise hits. Raising `--ocr-min-confidence` (Option B) is
brittle because the gopher false positives include an 84-confidence
`"po"` hit, forcing the threshold to climb to ~90 at the cost of
legitimate labels on conservative-Tesseract sheets. A
confidence-weighted score (Option C) adds expressive power but no
clear win over a count floor for the observed separation, at the cost
of an extra tunable.

### Slug shape filter

**Question:** Should sanitized slugs be rejected on shape grounds
beyond the existing "non-empty alphanumeric" check?

**Decision:** Reject sanitized slugs shorter than 3 characters.
Concretely, `sanitize_label` (or its caller) treats slugs of length
`< 3` the same as slugs with no alphanumeric content: the cell falls
back to coord-only naming, and the cell does not contribute to the
auto-resolution count check. The filter applies uniformly under
`--labels=on` and `--labels=auto`; there is no separate length floor
when the labels mode is forced.

**Rationale:** Of the four gopher-01 noise hits (`"1"`, `"po"`,
`"1ee"`, `"1oes"`), the two shortest (`"1"`, `"po"`) are the most
obviously non-label and the most consistent with random Tesseract
hallucinations on textured imagery. Length-3 keeps `"1ee"` and
`"1oes"` in play but, combined with the count floor, the gopher
sheet still resolves to `labels=off`. Length-3 also preserves
plausible 3-letter abbreviations (`"USA"`, `"ECG"`) as legitimate
labels for sheets we don't have yet. Length-4 would catch one more
gopher hit but rules out short legitimate labels (`"OK"`, `"NO"`,
`"USA"`) for no real gain on the current corpus. Rejecting all-digit
slugs (Option B) catches only one of the four gopher hits and would
break sheets with numeric labels, so it is rejected. Applying the
filter inside the slug-extraction path keeps the semantics consistent
between count-time gating and per-cell label assignment: a too-short
slug is treated as a sanitization failure, not a special case.

### Treatment of `--labels=off` filenames

**Question:** When auto resolves to `off`, should the cleanup logic in
this proposal change anything about the off-path?

**Decision:** No. SPRITE-001 already differentiates
`cell_r{r}c{c}.png` (labeled sheet, this cell's OCR failed) from
`r{r}c{c}.png` (unlabeled sheet); both this proposal's count-floor
gating and the slug shape filter preserve that distinction. Cells on
sheets that resolve to `labels=off` continue to use the unprefixed
`r{r}c{c}.png` form regardless of any per-cell OCR results that were
collected during the `auto` probe.

**Rationale:** The two filename shapes encode different kinds of
information: `cell_` flags a per-cell failure on a sheet that *does*
have labels, which is useful for debugging. Sheets that resolve to
`labels=off` have no labeled-cell baseline against which a "failure"
could be defined, so the prefix would be misleading. Nothing in the
trigger or filter changes touches that distinction.

## Design Decisions (Open)

None. All open questions resolved as of 2026-05-06.

## Milestones

1. Implement the count-based auto-resolution trigger and the
   length-3 slug shape filter in `src/sprite_unsheet/ocr.py`.
2. Add unit tests covering: single-positive no longer flips, count
   floor at the small-sheet boundary (`max(3, ...)`), count floor at
   the large-sheet boundary (`10%`), and slug filter rejecting
   sub-length-3 slugs at sanitize time.
3. Re-run reference fixtures, verify `--labels=auto` resolves to
   `off` for both gopher fixtures and `on` for hyottoko.
4. Resume Milestone 1.6 (golden-file tests).

## Decision Log

- 2026-05-06: Proposal created in `draft` status, surfaced during
  Milestone 1.6 attempt to verify that `gopher-01.png` auto-resolves to
  `labels=off`.
- 2026-05-06: Auto-resolution trigger settled on a count-based floor
  (Option A). Status advanced to `designing`. Concrete constants
  deferred until the slug shape filter is settled, because culling
  short noise slugs changes the count the floor must clear.
- 2026-05-06: Slug shape filter settled on rejecting sanitized slugs
  shorter than 3 characters (Option A, L=3). Filter applies inside
  the slug-extraction path so count-time gating and per-cell label
  assignment share the same predicate. Rejected all-digit-only
  filtering (Option B) for catching only one of four gopher hits and
  breaking numeric-label sheets.
- 2026-05-06: Auto-resolution constants locked at
  `>= max(3, ceil(0.10 * N_cells))`. Verified against fixtures: gophers
  at 2 hits / 35 cells stay below the floor of 3.5; hyottoko at ~60
  hits / 60 cells clears the floor of 6.
- 2026-05-06: `--labels=off` filename treatment confirmed unchanged.
  The `cell_` prefix continues to flag per-cell failures only on
  sheets with `labels=on`; `labels=off` sheets keep the unprefixed
  `r{r}c{c}.png` form.
- 2026-05-06: All open questions resolved. Status advanced to `accepted`.
- 2026-05-07: Scheduled into Phase 3 (`spec/phases/phase-3-ocr-count-floor.md`). Status advanced to `scheduled`. Phase 3
  sequences after Phase 2 (SPRITE-002) so the OCR strip is sane before retuning the auto-resolution trigger against
  fixture noise.
- 2026-05-08: Phase 3 closed. Re-running `--labels=auto` against the reference fixtures confirms the predicted
  separation: `gopher-01.png` and `gopher-02.png` resolve to `labels=off` with zero surviving above-threshold slugs;
  `hyottoko.png` resolves to `labels=on` with 30 surviving slugs, including legitimate 3-letter labels (`sad`, `hot`)
  that the length-3 filter correctly preserves. Status advanced to `implemented`.

## References

- SPRITE-001 §"Label mode" — the original auto-resolution design.
- SPRITE-002 — companion defect; partially upstream of this one but
  not a complete fix on its own.
- `src/sprite_unsheet/ocr.py:70-101` — the `resolve_labels_mode`
  implementation.
- `src/sprite_unsheet/ocr.py:58-67` — `sanitize_label` (no length floor).
- `spec/phases/phase-1-sprite-unsheet-cli.md` Milestone 1.6 — the
  blocked work that surfaced this.
