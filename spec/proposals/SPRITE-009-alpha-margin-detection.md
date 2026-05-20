# SPRITE-009: Alpha-aware margin detection for transparent-corner sheets

**Status:** draft
**Created:** 2026-05-19
**Updated:** 2026-05-19

## Dependencies

- SPRITE-008 (originating margin-detection heuristic; this proposal
  adds a recovery path for the alpha-corner case the SPRITE-008
  implementation explicitly bails out of).

## Summary

Teach `detect_margins` in `src/sprite_unsheet/geometry.py` to fall back
to an alpha-channel scan when the top-left corner pixel is fully
transparent. Today the function bails to `(0, 0, 0, 0)` in that case,
on the reasoning that alpha-keyed sheets pack each sprite with its own
transparent padding. That reasoning is correct for sheets where sprites
reach the sheet's outer perimeter, but it strands sheets where the
sprite grid sits inside a uniformly-transparent outer margin — the user
has to know to pass `--margin TOP RIGHT BOTTOM LEFT` by hand or accept
miscentered cells. Replace the bail-out with a scan that treats `alpha
> threshold` as content and applies the same `MIN_CONTENT_PIXELS = 2`
count floor SPRITE-008 already settled for the RGB path.

## Motivation

`examples/chort.png` is a 1024×1024 ChatGPT-generated sticker sheet with
a 3×4 chibi-demon grid. The four corner pixels are
`RGBA([158,112,59,0])` and similar — visibly brown in raw RGB, but
fully transparent because alpha=0. `detect_margins` (geometry.py:44-47)
returns `(0, 0, 0, 0)` for this sheet, and the resulting equal-thirds
slicing puts the bottom of row 1 inside row 2's cloud sprite. The
default invocation:

```sh
uv run sprite-unsheet examples/chort.png --rows 3 --cols 4 --out tmp/chort --labels off
```

emits `tmp/chort/r1c1.png` with the top of the row-2 cloud sprite
hanging off the bottom of the row-1 chort. Passing the alpha-content
bbox manually fixes it:

```sh
uv run sprite-unsheet examples/chort.png --rows 3 --cols 4 --out tmp/chort --labels off \
  --margin 80 31 120 37
```

The user has to derive `80 31 120 37` either by reading the source or
by running a one-off Python snippet against the alpha channel. The
auto-detect heuristic has the information it needs — the alpha channel
makes content vs. background unambiguous — but the SPRITE-008
implementation refuses to use it.

The SPRITE-008 docstring captures the original concern: "alpha-keyed
sheets pack each sprite with its own transparent padding, and scanning
would mistake per-cell padding for sheet margin." That concern only
holds when sprites do not touch the outer perimeter and the per-cell
padding shows up as continuous transparent bands at the edges. In
practice the failure mode of alpha-scanning a sprite-to-edge sheet is
benign: the scan returns `(0, 0, 0, 0)`, which is exactly the current
bail-out value. `examples/gopher-03.png` (alpha-corner, sprites
touching every edge) demonstrates this: alpha-scan also returns
`0/0/0/0`, so the new path costs that fixture nothing.

## Empirical measurement

Alpha-content bounding boxes for the alpha-corner fixtures available
today, computed by scanning rows and columns for the first run with
`>= 2` pixels of `alpha > 0`:

| Fixture | Sheet size | Top | Right | Bottom | Left |
|---------|------------|-----|-------|--------|------|
| chort | 1024×1024 | 80 | 31 | 120 | 37 |
| gopher-03 | 1210×864 | 0 | 0 | 0 | 0 |

`chort.png` recovers a non-trivial margin that the current heuristic
returns as zero. `gopher-03.png` (sprites touching every edge) returns
the same `0/0/0/0` the bail-out already produces, so the new path is a
no-op on that fixture and on any future sheet shaped the same way.

The existing RGB-path fixtures (`gopher-01`, `gopher-02`, `hyottoko`)
are not affected: their corners are opaque, so they continue to take
the SPRITE-008 RGB-divergence path with the values recorded in
SPRITE-008's empirical table (`0/0/0/0`, `4/0/0/0`, `13/10/3/19`).

## Design Decisions (Settled)

### Recovery path

**Decision:** When `image.mode in ("RGBA", "LA")` (or the
`P`-with-transparency case the existing function handles) and the
top-left corner pixel has `alpha == 0`, run an alpha-content scan
instead of bailing out. Treat `alpha > 0` (subject to the open
threshold question below) as content; reuse the existing
`MIN_CONTENT_PIXELS = 2` count floor; return the first content
row/column from each edge in the same `(top, right, bottom, left)`
shape as the RGB path. If the alpha scan finds no content (fully
transparent sheet), return `(0, 0, 0, 0)`.

**Rationale:** The alpha channel is unambiguous: `alpha == 0` cannot
be foreground, and the count floor handles the same single-pixel-noise
case SPRITE-008 ran into on hyottoko. Mirroring the RGB path's shape
keeps the function's two branches structurally identical, which keeps
the unit-test surface small.

### Override precedence unchanged

**Decision:** `--margin TOP RIGHT BOTTOM LEFT` continues to bypass
detection entirely. The new alpha path only runs when no override is
supplied.

**Rationale:** Matches the SPRITE-008 contract; the CLI surface does
not change.

### Out of scope: gutter detection

**Decision:** Inter-sprite gutters inside an alpha-keyed sheet remain
out of scope, consistent with SPRITE-008's gutter deferral. This
proposal only relocates the outer grid origin.

**Rationale:** Same reasoning as SPRITE-008 §"Gutters out of scope":
the detection strategy for gutters is different (periodic-stripe
detection at known stride) and conflating them expands the design
surface without empirical justification. The chort sheet does not
exhibit a gutter problem; sprites bleed across the geometric cell
boundary because of sprite layout, not because of an undetected
gutter.

## Design Decisions (Open)

### Alpha threshold

**Question:** Should the alpha-content predicate be `alpha > 0`
(any non-zero pixel counts as content) or `alpha >= K` for some small
`K` (e.g., 8 or 16) that filters feathered antialiasing fringe?

**Candidates:**

- `alpha > 0`. Simplest; matches the spirit of "is this pixel painted
  at all?". The chort alpha distribution includes values
  `{1, 3, 4, 5, 11, 14, 15, 16, 17, 21, 24, 25, 28, 32, ...}` outside
  the fully-opaque cluster, so a `> 0` predicate would treat the
  faintest antialiasing trail as content. On chort the measured
  bbox `(37, 80) → (992, 903)` already uses `> 0` and matches the
  visible sprite extent.
- `alpha >= 16` (or similar). Filters the faintest fringe. Risks
  shaving a pixel or two off cells where the outermost sprite
  pixel is only barely opaque. No fixture observed where this
  would have changed the answer.

**Revisit hook:** Settle during design review. If left open at
implementation time, the implementing phase's eyeball milestone (an
overlay-PNG inspection against chort and gopher-03) must explicitly
record which threshold was used and whether the detected bbox looks
right under that threshold.

### Manifest source taxonomy

**Question:** Should `manifest.json`'s `margin.source` field grow a
third value to distinguish the alpha path from the RGB path, or stay
binary?

**Candidates:**

- Keep binary: `"detected" | "explicit"`. Smallest schema change
  (none). Loses the ability to tell from the manifest alone which
  detection branch ran.
- Split: `"detected-rgb" | "detected-alpha" | "explicit"`. Lets the
  regression contract notice if a fixture flips between branches
  (e.g., if a future change to corner-alpha handling redirects a
  fixture's detection path). Costs a manifest schema bump and a
  golden regen for every fixture.

**Revisit hook:** Settle during design review. If left open at
implementation time, the question must be resolved before the
manifest-update milestone touches `manifest.py`, because the schema
shape determines the golden regen scope.

### Fixture promotion

**Question:** Should `examples/chort.png` and `examples/gopher-03.png`
become pixel-locked golden fixtures (`tests/test_chort_golden.py`,
`tests/test_gopher_03_golden.py`) under this proposal, or stay as
ad-hoc example assets?

**Candidates:**

- Promote both. Chort is the alpha-corner-with-outer-margin case the
  proposal exists to fix; gopher-03 is the alpha-corner-without-outer-
  margin case that proves the fallback doesn't hurt that shape.
  Locking both encodes the contract that the new path produces the
  measured margins.
- Promote chort only. Gopher-03 returns `0/0/0/0` regardless of which
  branch runs; the pixel-lock would not catch a regression specific to
  the alpha path.
- Promote neither. Keep them as examples; rely on unit tests in
  `tests/test_geometry.py` for the heuristic.

**Revisit hook:** Settle during design review. If left open at
implementation time, the answer is owned by the first milestone of
the implementing phase, because it determines whether any
`tests/goldens/<fixture>/` directories get created.

## Milestones

To be scheduled into a new phase once accepted. Tentative four
milestones, intended to be mirrored 1:1 into the phase document:

1. Extend `detect_margins` in `src/sprite_unsheet/geometry.py` with the
   alpha-content scan path. Replace the unconditional bail-out at
   geometry.py:44-47 with a branch that runs the alpha scan when the
   corner is transparent and falls back to `(0, 0, 0, 0)` only if the
   alpha scan finds no content. Add unit tests covering: corner-alpha-
   zero with non-zero outer margin (chort-shaped synthetic fixture),
   corner-alpha-zero with sprites at every edge (gopher-03-shaped
   synthetic fixture), and corner-alpha-zero with fully transparent
   sheet (degenerate case returns zeros).
2. If the manifest source taxonomy lands as a split, update
   `src/sprite_unsheet/manifest.py` to emit the new value and
   regenerate golden manifests for every fixture. If it stays binary,
   skip this milestone.
3. Run the slicing pipeline against `examples/chort.png` and
   `examples/gopher-03.png` and produce overlay PNGs via a chort-aware
   extension of `scripts/inspect_margins.py`. Hand the overlays to the
   user for an eyeball pass; record the verdict (and the resolved
   alpha threshold, per the open question) in the phase document.
   If fixture promotion lands, regenerate the corresponding goldens
   via `uv run pytest --update-golden` against the new tests, then
   re-run `make test` and `make lint` without `--update-golden`.
4. Mark SPRITE-009 as `implemented`. Append a Decision Log entry to
   SPRITE-008 noting that the alpha-corner bail-out has been replaced.
   Update `spec/proposals/index.md` and `spec/phases/index.md`.

## Decision Log

- 2026-05-19: Proposal created in `draft` status. Filed after a user
  invocation of `sprite-unsheet` against `examples/chort.png`
  produced miscentered cells because the SPRITE-008 alpha-corner
  bail-out returned `(0, 0, 0, 0)` despite the sheet having an 80/31/
  120/37 outer margin. Alpha-bbox measurement on the two
  alpha-corner fixtures available today confirms the proposed scan
  recovers the right margin on chort and stays at zeros on gopher-03.
  Three design decisions left open for design review: alpha
  threshold, manifest source taxonomy, fixture promotion. Each has
  its revisit hook tied to a specific milestone of the implementing
  phase so an unsettled decision cannot slip past the implementation
  boundary.

## References

- SPRITE-008 §"Margin detection heuristic" — the RGB-path heuristic
  this proposal augments without replacing.
- SPRITE-008 §"Gutters out of scope" — the matching scope-out
  decision this proposal mirrors for inter-sprite gutters.
- `src/sprite_unsheet/geometry.py:24-61` — the `detect_margins`
  function to be extended; the alpha-corner bail-out is at
  geometry.py:44-47.
- `src/sprite_unsheet/cli.py` — no changes expected; the
  `--margin TOP RIGHT BOTTOM LEFT` override continues to bypass
  detection.
- `src/sprite_unsheet/manifest.py` — possibly touched, depending on
  the manifest source taxonomy decision.
- `scripts/inspect_margins.py` — the diagnostic to be extended to
  cover the alpha-corner fixtures; output under
  `tmp/inspect-margins/`.
- `examples/chort.png` — primary motivating fixture; alpha-bbox
  `(37, 80) → (992, 903)`.
- `examples/gopher-03.png` — the alpha-corner sprites-touching-edges
  case; alpha-bbox `(0, 0) → (1209, 863)`.
