# SPRITE-003: Keying auto-detection misclassifies the gopher fixtures

**Status:** draft
**Created:** 2026-05-06
**Updated:** 2026-05-06

## Dependencies

- SPRITE-001 (originating pipeline; this proposal patches one of its
  per-sheet resolution stages, or replaces a fixture).

## Summary

`masking.resolve_keying_mode("auto")` decides between `color` (corner
flood-fill) and `alpha` (pass-through) by checking whether the input has
non-uniform alpha. SPRITE-001's settled decision asserts that
`gopher-{01,02}.png` "ship with a clean alpha channel" — i.e., have
transparent backgrounds — and so should resolve to `alpha`. They don't.
Both gopher fixtures, and `hyottoko.png`, are RGBA-mode files where every
single pixel has alpha=255. Auto correctly returns `color` for all three,
but this contradicts SPRITE-001's narrative that one of the two pixel-locked
golden tests (`gopher-01`) exercises the `alpha` branch.

## Motivation

This blocks Milestone 1.6 (golden-file tests) of Phase 1: the spec calls
for one pixel-locked golden per code path (`color`-keyed labeled,
`alpha`-pass unlabeled), but no shipped fixture exercises the alpha branch
end-to-end. Either the fixtures need to be re-sourced with real
transparency, or the auto-detection heuristic needs to recognize sheets
where the foreground is alpha-clean even if the file ships fully opaque.

## Reproduction

```sh
uv run python -c "
from PIL import Image
import numpy as np
for name in ['gopher-01.png', 'gopher-02.png', 'hyottoko.png']:
    img = Image.open(f'examples/{name}')
    arr = np.array(img)
    a = arr[..., 3] if img.mode == 'RGBA' else None
    if a is None:
        print(name, 'mode:', img.mode, '(no alpha channel)')
    else:
        u = np.unique(a)
        print(name, 'mode:', img.mode, 'alpha unique:', u.tolist())
"
```

Output (verified 2026-05-06):

```text
gopher-01.png mode: RGBA alpha unique: [255]
gopher-02.png mode: RGBA alpha unique: [255]
hyottoko.png  mode: RGBA alpha unique: [255]
```

All three fixtures are RGBA with alpha=255 everywhere. Auto-resolution
produces `color` for all three.

## Root cause analysis

SPRITE-001's "Keying mode" decision (`spec/proposals/SPRITE-001-sprite-unsheet-cli.md`
§"Keying mode"):

> In `auto`, inspect the input. If it is RGBA with non-uniform alpha
> (some pixels translucent or transparent), pass the alpha channel
> through unchanged as the mask. Otherwise, run the corner-flood-fill
> pipeline described under "Pipeline".

`src/sprite_unsheet/masking.py:15-40` implements exactly this. The bug is
not in the implementation — it is in the proposal's premise about the
input fixtures. The gopher PNGs were assumed to ship with a transparent
background; they don't.

Two distinct angles to fix:

**Angle A — fix the fixtures.** Re-export `gopher-01.png` and
`gopher-02.png` from a source with alpha enabled, so the background is
genuinely transparent. The shipped pipeline keeps its current heuristic;
golden tests cleanly cover both branches.

**Angle B — fix the heuristic.** Detect "alpha-clean" inputs that ship as
opaque RGBA but where the corners are uniformly some "background-like"
color. In practice this means sniffing the four corners and promoting to
some keying behavior accordingly. This is harder to specify cleanly: the
gophers' corners are uniformly black (RGB 0,0,0) which is also a perfectly
valid foreground color elsewhere.

## Design Decisions (Settled)

None yet.

## Design Decisions (Open)

### Which angle to take

**Candidates:**

1. **Re-source the gopher fixtures (Angle A).** Cleanest.
   `examples/gopher-{01,02}.png` get replaced with versions that have
   `tRNS`/full-alpha transparency for the background. `keying=auto`
   correctly resolves to `alpha`. SPRITE-001's narrative becomes accurate
   without code changes. Cost: requires access to original source assets
   or willingness to derive new transparent fixtures from the current
   ones (e.g., by running the existing color-keyed pipeline once and
   committing its output as the new fixture). The latter is a chicken-
   and-egg loop that defeats the test's purpose.
2. **Drop the alpha-pass branch from Phase 1 acceptance criteria.**
   Pixel-locked goldens cover only the `color` branch (with
   `--labels=on` on hyottoko and `--labels=off` on a gopher); the
   `alpha` branch ships with unit tests on `resolve_keying_mode` and
   `alpha_passthrough` only. Cost: leaves `keying=alpha` end-to-end
   unverified until a real alpha-bearing fixture appears.
3. **Add a synthetic alpha-bearing fixture for the test only.** Generate
   a small fixture in `tests/fixtures/` (e.g., a 2-row × 3-col sheet of
   colored shapes on transparent background, hand-built with PIL in a
   conftest fixture or committed as a PNG). Cover the alpha branch
   end-to-end against the synthetic fixture, drop it from the
   reference-fixture goldens.

### Should the auto heuristic also consider corner-color uniformity?

Even if Angle 1 or 3 lands, the heuristic could still grow a secondary
trigger: "if input is opaque RGBA but all four corners share the same
color within `--bg-tolerance`, resolve to `color` mode." Today this is
implicit (the heuristic resolves to `color` for any opaque input) and
works correctly for hyottoko. Worth confirming we don't want to do
anything more clever here.

## Milestones

To be defined once the design decisions are settled. Most likely shape
under Angle 3:

1. Add a synthetic alpha-bearing fixture under `tests/fixtures/`.
2. Add a pixel-locked golden test against the synthetic fixture
   exercising the `alpha` branch end-to-end.
3. Update SPRITE-001's testing strategy section to reflect the new
   fixture split (reference fixtures cover color branch; synthetic
   covers alpha branch).
4. Resume Milestone 1.6.

## Decision Log

- 2026-05-06: Proposal created in `draft` status, surfaced during
  Milestone 1.6 attempt to verify that `gopher-01.png` exercises the
  `keying=alpha` branch.

## References

- SPRITE-001 §"Keying mode" — the original design assuming gophers ship
  with non-uniform alpha.
- SPRITE-001 §"Testing strategy" — assigns `gopher-01.png` to the
  alpha-pass test branch.
- `src/sprite_unsheet/masking.py:15-40` — the auto-detect implementation
  (correct per the spec, blocked by the fixture mismatch).
- `spec/phases/phase-1-sprite-unsheet-cli.md` Milestone 1.6 — the
  blocked work that surfaced this.
