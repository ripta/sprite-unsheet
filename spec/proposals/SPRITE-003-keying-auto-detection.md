# SPRITE-003: Keying auto-detection misclassifies the gopher fixtures

**Status:** implemented
**Created:** 2026-05-06
**Updated:** 2026-05-08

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

### Which angle to take

**Decision:** Option 3 — add a synthetic alpha-bearing fixture under
`tests/fixtures/` and exercise the alpha branch against it. Real gopher
fixtures cover only the color branch going forward.

**Form:** committed PNG bytes, not conftest-built. Hand-build the PNG once
with PIL, commit as a static binary under `tests/fixtures/`. This matches
the existing real-fixture pattern so per-cell digest goldens ride on stable
input bytes rather than on a generator function.

**Rationale:** Re-sourcing the gophers (Option 1) has no clean source —
deriving new transparent fixtures from the current ones by running
flood-fill once and committing the output is a chicken-and-egg loop that
makes the test lock its own algorithm output as input. Dropping the
alpha-pass golden (Option 2) leaves the end-to-end alpha path
(extraction → passthrough → composite → manifest) without regression
coverage and contradicts SPRITE-001's "one golden per branch" promise.
Option 3 is hermetic, fast, deterministic, and unblocks SPRITE-005
without external asset dependencies.

### Auto heuristic stays as-is on corner-color uniformity

**Decision:** No change to `resolve_keying_mode`. The current binary
check — RGBA with non-uniform alpha → `alpha`, otherwise → `color` —
remains the auto behavior. No corner-color sniffing, no warning channel,
no third resolution path.

**Rationale:** The current heuristic resolves all three reference
fixtures correctly. The original concern (gophers should land on
`alpha`) is resolved by the synthetic-fixture decision above plus the
existing `--keying=alpha` explicit override. Adding a corner-uniformity
warning or a uniform-corner promotion path is speculative without a
concrete failing input, and either path adds tunables (warn threshold,
or a third code branch) that aren't motivated by an observed regression.

## Design Decisions (Open)

None.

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
- 2026-05-06: Status advanced to `designing`. Settled "which angle to
  take": Option 3 — synthetic alpha-bearing fixture committed as a PNG
  under `tests/fixtures/`. Real gophers stay as color-branch coverage.
- 2026-05-06: Settled "corner-color uniformity heuristic": no change.
  Auto stays binary on alpha non-uniformity; explicit `--keying=alpha`
  remains the override. No warning channel, no third resolution path.
- 2026-05-06: Status advanced to `accepted`; ready for scheduling into a
  phase.
- 2026-05-07: Scheduled into Phase 4 (`spec/phases/phase-4-synthetic-alpha-fixture.md`). Status advanced to `scheduled`.
  The pixel-locked golden against the synthetic fixture is carried by Phase 5 (SPRITE-005); Phase 4 only ships the
  fixture and the testing-strategy doc update.
- 2026-05-08: Status advanced to `implemented`. Phase 4 closed as COMPLETE: Milestone 4.1 committed
  `tests/fixtures/synth-alpha-2x2.png` and its PIL builder; Milestone 4.2 rewrote SPRITE-001's testing-strategy section
  and decision log to record the fixture split (real gophers cover color; synthetic fixture covers alpha).

## References

- SPRITE-001 §"Keying mode" — the original design assuming gophers ship
  with non-uniform alpha.
- SPRITE-001 §"Testing strategy" — assigns `gopher-01.png` to the
  alpha-pass test branch.
- `src/sprite_unsheet/masking.py:15-40` — the auto-detect implementation
  (correct per the spec, blocked by the fixture mismatch).
- `spec/phases/phase-1-sprite-unsheet-cli.md` Milestone 1.6 — the
  blocked work that surfaced this.
