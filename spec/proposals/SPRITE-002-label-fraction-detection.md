# SPRITE-002: Label-fraction detection misfires across reference fixtures

**Status:** implemented
**Created:** 2026-05-06
**Updated:** 2026-05-07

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

```text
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

### How aggressive should the detector be?

**Decision:** Remove projective label-band detection. Always use the default
fraction `0.22` unless `--label-fraction` is passed on the command line.
`geometry.detect_label_fraction` and its tests are deleted; `cli.py` no longer
calls it.

**Rationale:** The detector reports high-confidence answers that are wrong on
every reference fixture: hyottoko gets `0.03` against the true `0.22`, the
gophers get `0.39` and `0.48` against "there is no band". On the current
fixture set the detector produces zero correct outputs while introducing a
failure mode invisible to the confidence-fallback gate. The fallback `0.22`
already produces the right answer on the one labeled sheet, and the gophers'
fraction does not matter because they resolve to `labels=off`. Removing
detection eliminates ~50 lines, removes the high-confidence-wrong failure
mode, and simplifies the auto-resolution flow without losing any value
currently delivered. `--label-fraction` remains the escape hatch for sheets
with non-22% bands. If novel band sizes become common, a structural
segmentation detector can be filed as a follow-up proposal at that point,
with more inputs to validate against. Supersedes SPRITE-001 §"Label-band
split", which prescribed per-sheet projective detection with a 0.22
fallback; now the fallback is the only path.

### Should `--labels=auto` use the detected fraction at all when not labeled?

**Decision:** Moot under the previous decision. With detection removed,
`--labels=auto` always uses `0.22` (or `--label-fraction` if set) for OCR
probing, then makes the labeled-vs-unlabeled call from OCR confidence. There
is no detection signal left to short-circuit on. Refining the OCR-side
trigger to stop flipping to `labels=on` on a single noise hit is SPRITE-004's
problem.

**Rationale:** The original question only existed because detection produced
a separate signal that auto could consult. Removing detection collapses the
question.

### Failure mode: "no band detected"

**Decision:** Moot under the previous decision. With detection removed there
is no return type to extend — the band-fraction is a constant `0.22` (or the
user-supplied override) and not the output of an analysis step.

**Rationale:** This question only existed as a follow-on to options 2 or 3
of the detector-aggressiveness question. Picking option 1 (fallback-only)
removes the API surface that would have needed a "no band" sentinel.

## Design Decisions (Open)

None. All open questions resolved as of 2026-05-06.

## Milestones

To be defined once the design decisions are settled. Likely shape: one
milestone for the algorithm change, one for adjusting the auto-resolution
flow, one for re-running the goldens.

## Decision Log

- 2026-05-06: Proposal created in `draft` status, surfaced during
  Milestone 1.6 attempt to lock golden output for `examples/hyottoko.png`.
- 2026-05-06: Decided to remove projective label-band detection and always
  use the default `0.22` (or `--label-fraction` if set). Supersedes
  SPRITE-001 §"Label-band split". Status advanced to `designing`.
- 2026-05-06: Auto-mode short-circuit and "no band detected" return-type
  questions collapsed by the detector-removal decision; nothing left to
  short-circuit on and no return type to extend.
- 2026-05-06: All open questions resolved. Status advanced to `accepted`.
- 2026-05-07: Scheduled into Phase 2 (`spec/phases/phase-2-remove-label-band-detection.md`). Status advanced to
  `scheduled`.
- 2026-05-07: Phase 2 complete. `geometry.detect_label_fraction` and its tests are gone; `cli.py` uses the constant
  `_DEFAULT_LABEL_FRACTION = 0.22` unless `--label-fraction` overrides. Status advanced to `implemented`.

## References

- SPRITE-001 §"Label-band split" — the original design that this
  detector implements.
- `src/sprite_unsheet/geometry.py:58-109` — the misfiring detector.
- `spec/phases/phase-1-sprite-unsheet-cli.md` Milestone 1.6 — the
  blocked work that surfaced this.
