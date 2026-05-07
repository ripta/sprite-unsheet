# SPRITE-002: Label-fraction detection misfires across reference fixtures

**Status:** draft
**Created:** 2026-05-06
**Updated:** 2026-05-06

## Dependencies

- SPRITE-001 (originating pipeline; this proposal patches one of its
  per-sheet resolution stages).

## Summary

`geometry.detect_label_fraction` is supposed to identify the bottom-band
fraction of each cell that holds the label, with a confidence score that
gates a fallback to `0.22`. Empirically it produces high-confidence
*wrong* answers on all three reference fixtures: hyottoko (the actually
labeled sheet) gets `0.03`, the gophers (unlabeled) get `0.39` and `0.48`.
The fallback path is never taken because confidence reads `> 0.82` in
every case.

The downstream effect is that Milestone 1.6 cannot lock pipeline output as
goldens: hyottoko's labels are OCR'd against a ~4px strip and produce
garbage slugs (`metfff`, `eesrrfees`), and the gopher fixtures route their
pseudo-label band through OCR even though there are no labels to find.

## Motivation

This blocks Milestone 1.6 (golden-file tests) of Phase 1. It also makes the
shipped pipeline produce visibly wrong filenames on the one fixture that
actually has labels. Milestone 1.5's manual smoke didn't catch it because
the manual review only spot-checked PNGs, not labels.

## Reproduction

```sh
uv run python -c "
from PIL import Image
from sprite_unsheet.geometry import detect_label_fraction
for name, rows, cols in [('hyottoko.png', 6, 10), ('gopher-01.png', 5, 7), ('gopher-02.png', 5, 7)]:
    img = Image.open(f'examples/{name}')
    fr, conf = detect_label_fraction(img, rows, cols)
    print(f'{name}: fraction={fr:.5f} confidence={conf:.5f} cell_h={img.size[1]//rows}')
"
```

Output (verified 2026-05-06):

```
hyottoko.png:   fraction=0.03125 confidence=0.89028 cell_h=128
gopher-01.png:  fraction=0.47674 confidence=0.84218 cell_h=172
gopher-02.png:  fraction=0.38953 confidence=0.82757 cell_h=172
```

Hyottoko's actual label band is approximately `0.22` of cell height (the
spec's fallback). The gophers have no label band; the correct answer is
either "no signal, fall back" or "no labels, return zero confidence".

## Root cause analysis

`src/sprite_unsheet/geometry.py:58-109`:

1. The detector projects the bottom half of each row's strip into a 1D
   intensity profile, averages across rows, and takes
   `argmax(|np.diff(signal)|)` as the band boundary.
2. Confidence is `peak / (peak + median + epsilon)`.

Two distinct failure modes:

**Hyottoko (label band on textured-black background)**: The label band's
text is a small white-on-black region near the bottom of each cell. The
strongest gradient in the bottom-half projection is the *trailing edge* of
the text glyphs — where text returns to black background near the bottom
of the cell — not the leading edge that separates glyph from label band.
`peak_idx` is therefore near the end of the strip, and
`label_pixels = common_len - peak_idx` becomes tiny (~4px). Confidence is
high because the text gradient is sharp relative to background median.

**Gophers (no label band)**: The bottom half of each gopher cell contains
the bottom of the sprite (legs, body curves), which has internal edges
much sharper than empty background. `argmax` finds *some* edge in the
sprite body and reports it as a band boundary. Confidence is high for the
same reason — sharp local gradient against quieter median.

The confidence metric does not distinguish "found a real band boundary"
from "found a sharp local gradient that happens to be the brightest
thing in the bottom half." It also implicitly assumes there *is* a band;
it has no way to report "no band detected."

## Design Decisions (Settled)

None yet. All decisions are open pending discussion.

## Design Decisions (Open)

### How aggressive should the detector be?

**Candidates:**

1. **Replace the heuristic with the fallback by default; require explicit
   `--label-fraction` to override.** Simplest. Works for the two reference
   sheets (hyottoko at 0.22, gophers at any value since `--labels off`
   skips the band). Costs auto-detection on future fixtures with novel
   label-band sizes.
2. **Tighten the confidence metric so the current detector returns
   "weak" on these inputs.** Examples: require the peak gradient to be
   `>= K * std(diffs)` (not median), require the peak's position to be
   in a sane range like `[0.10, 0.40]` of cell height, require multiple
   adjacent rows to agree on the same `peak_idx`. Keeps auto-detection
   alive but adds parameters that themselves need tuning.
3. **Replace the algorithm.** Detect the band by looking for a *constant
   intensity zone* (background color) sandwiched between a glyph band
   and a label band, rather than by gradient peak. Effectively a
   2-class segmentation along the y-axis using Otsu on the row-mean
   intensity. More principled but a much larger code change.

### Should `--labels=auto` use the detected fraction at all when not labeled?

Today, even when auto-resolution lands on `labels=off`, the detector still
runs to pick a fraction for the OCR-probing step. If detection is broken,
auto's `off` decision can be made against the wrong band (which feeds back
into SPRITE-004). One option here is to short-circuit: when `--labels=auto`
and detection confidence is weak, skip OCR probing entirely and resolve to
`off`.

### Failure mode: "no band detected"

The current return type `(fraction, confidence)` cannot express "no band."
A `None` return or a sentinel low-confidence value is needed if option 2
or 3 above is taken.

## Milestones

To be defined once the design decisions are settled. Likely shape: one
milestone for the algorithm change, one for adjusting the auto-resolution
flow, one for re-running the goldens.

## Decision Log

- 2026-05-06: Proposal created in `draft` status, surfaced during
  Milestone 1.6 attempt to lock golden output for `examples/hyottoko.png`.

## References

- SPRITE-001 §"Label-band split" — the original design that this
  detector implements.
- `src/sprite_unsheet/geometry.py:58-109` — the misfiring detector.
- `spec/phases/phase-1-sprite-unsheet-cli.md` Milestone 1.6 — the
  blocked work that surfaced this.
