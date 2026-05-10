# Phase 9: Margin-aware sprite-sheet slicing

**Goal**: Teach `geometry.slice_cells` to detect and respect margins around the cell grid, expose a `--margin` CLI
override, record the resolved margin in the manifest, and re-introduce the hyottoko pixel-lock against
margin-corrected output.
**Status**: IN PROGRESS
**Complexity**: MEDIUM
**Dependencies**: Phase 8

## Scope

Implements: SPRITE-008.

## Problem Statement

`examples/hyottoko.png` has a 13px top and 19px left margin around its 6×10 grid; `examples/gopher-02.png` has a 4px
top margin. `geometry.slice_cells` floor-divides the full sheet dimensions by the row/column counts, silently
including margin pixels in the row 0 / column 0 cells and accumulating drift across the rest. On hyottoko, row 0
cells are clipped at the top of the head; the drift shrinks monotonically until row 5, where it's down to ~3px. The
defect was masked during SPRITE-005 / Phase 7 because the empirical review focused on a small set of cells and on
flood-fill behavior, not on sheet geometry.

The defect class is independent of SPRITE-006/007's flood-fill problem and would be present at any `--bg-tolerance`
value on every run against any margined sheet. Phase 8 explicitly carved the hyottoko golden re-lock out of its scope
to avoid laundering miscentered bytes; this phase closes that loop. After this phase, gutter detection (the 2px gray
rules between hyottoko cells) remains out of scope; the eyeball milestone is the revisit hook for whether SPRITE-009
needs to exist.

## Design Decisions

All design decisions settled in SPRITE-008 (corner-divergence detection heuristic with a 15-per-channel threshold;
required four-int `--margin TOP RIGHT BOTTOM LEFT` override; `margin` object in the manifest with `source` field;
`source_bbox` stays in original-sheet coordinates; gutters out of scope). This phase carries them out.

## Milestones

| Milestone | Description | Status |
|-----------|-------------|--------|
| 9.1 | Add `detect_margins`; teach `slice_cells` to respect margins | DONE |
| 9.2 | Wire `--margin TOP RIGHT BOTTOM LEFT` flag into the CLI | DONE |
| 9.3 | Extend the manifest with the `margin` object | DONE |
| 9.4 | Detect/sweep, eyeball pass, re-introduce hyottoko pixel-lock, regenerate goldens | DONE |
| 9.5 | Update proposals and indexes; advance SPRITE-008 to `implemented` | NOT STARTED |

### Milestone 9.1: Add `detect_margins`; teach `slice_cells` to respect margins

Tasks:

- Add `detect_margins` to `src/sprite_unsheet/geometry.py` using the corner-divergence heuristic: scan from each edge
  for the first row/column where any pixel diverges from the top-left corner pixel by more than 15 per RGB channel.
  The four offsets become the resolved margins.
- Update `slice_cells` to take an explicit margin and slice within `(left, top, width-right, height-bottom)`. Keep
  `source_bbox` in original-sheet coordinates so callers can locate a cell back in the input.
- Add unit tests covering: zero-margin fixture, asymmetric-margin fixture, explicit-margin override, and an edge case
  where the inner region is too small for the requested grid.

### Milestone 9.2: Wire `--margin TOP RIGHT BOTTOM LEFT` flag into the CLI

Tasks:

- Add `--margin TOP RIGHT BOTTOM LEFT` to `src/sprite_unsheet/cli.py`. All four integers are required when the flag is
  given; reject single-value or partial forms.
- Resolve to detected margins when the flag is absent; pass the resolved tuple plus its `source` ("detected" or
  "explicit") through to the manifest builder.

### Milestone 9.3: Extend the manifest with the `margin` object

Tasks:

- Extend `src/sprite_unsheet/manifest.py` with a top-level `margin` object: `top`, `right`, `bottom`, `left` (ints),
  plus `source` (`"detected"` or `"explicit"`).
- Update `tests/goldens/*/manifest.json` golden bytes for all three fixtures so the schema addition lands
  consistently. Where appropriate, regenerate manifests rather than hand-editing.

### Milestone 9.4: Detect/sweep, eyeball pass, re-introduce hyottoko pixel-lock, regenerate goldens

Tasks:

- Run `uv run python scripts/inspect_margins.py` and produce the overlay PNGs under `tmp/inspect-margins/` showing
  the detected margin rectangle in red and the implied cell grid in green.
- Run `uv run python scripts/bleed_sweep.py` and produce the per-cell strips under `tmp/bleed-sweep/` for the
  corrected hyottoko output.
- Hand the artifacts to the user for an eyeball pass against (a) the detected margins on all three fixtures via the
  overlays, and (b) the corrected hyottoko cell crops via the strips. Per the SPRITE-007 process change, the scan is
  full-sheet, not just the cells named in the originating defect. Record the user's verdict inline in this phase
  document — including whether the residual gutter ridge on hyottoko warrants filing SPRITE-009. Null findings ("no
  surprising changes") are recorded explicitly.
- Re-introduce `tests/test_hyottoko_golden.py`'s pixel-lock assertions, reversing the Phase 8 transitional downgrade.
  Remove the docstring note that pointed at SPRITE-008.
- Regenerate goldens via `uv run pytest --update-golden tests/test_hyottoko_golden.py tests/test_gopher_01_golden.py`.
- Re-run `make test` and `make lint` without `--update-golden` and confirm both pass.

#### Eyeball-pass verdict (2026-05-09)

First pass against the original `any()`-based detector flagged a defect: hyottoko's right and bottom margins
detected as `0` despite a visible right-edge background band on rows 1–2. Pixel inspection confirmed a single
anomalous edge pixel at `(767, 1407)` (RGB `[50, 49, 47]` vs corner `[30, 32, 31]`, divergence 20) was tripping
the "any pixel diverges" criterion and collapsing both margins. The heuristic was tightened in this milestone:
a row/column counts as content only when at least `MIN_CONTENT_PIXELS = 2` pixels diverge from the corner by
more than `BG_DIVERGENCE`. See SPRITE-008 Decision Log entry 2026-05-09 (heuristic refinement).

After the tightening, detected margins are: gopher-01 `0/0/0/0`, gopher-02 `4/0/0/0`, hyottoko `13/10/3/19`.
User confirmed via the regenerated overlays and the hyottoko cell strips that the corrected slicing looks
right ("with the changes in the margin of hyottoko, the grids pretty much align correctly now"). No
residual gutter ridge visible in the overlays — **SPRITE-009 not filed; gutter follow-up closed out**. No
other surprising findings on the full-sheet scan.

### Milestone 9.5: Update proposals and indexes; advance SPRITE-008 to `implemented`

Tasks:

- Mark SPRITE-008's Milestones section entries as done. Add a Decision Log entry recording phase completion and
  whether the gutter follow-up (SPRITE-009) is being filed. Advance SPRITE-008 status from `scheduled` to
  `implemented`.
- Append a Decision Log entry to `spec/proposals/SPRITE-007-tighten-bg-tolerance-default.md` recording that the
  hyottoko pixel-lock has been restored under SPRITE-008. Status stays `implemented`.
- Update `spec/proposals/index.md`: SPRITE-008 status column → `implemented`.
- Update `spec/phases/index.md`: Phase 9 status → `COMPLETE`, progress → `5/5`.

## Tracking Artifacts

- `spec/phases/index.md` — phase row goes `PLANNED` → `IN PROGRESS` at Milestone 9.1 start; flips to `COMPLETE` after
  Milestone 9.5. Progress increments per milestone close.
- `spec/phases/phase-9-margin-aware-slicing.md` (this file) — milestone status updates as work progresses; the user's
  eyeball-pass verdict and the SPRITE-009 gutter-follow-up decision are recorded in Milestone 9.4.
- `spec/proposals/SPRITE-008-margin-aware-slicing.md` — Milestones section status updates; Decision Log entries on
  phase start and phase close; status flips `scheduled` → `implemented` at phase close.
- `spec/proposals/SPRITE-007-tighten-bg-tolerance-default.md` — Decision Log entry recording the hyottoko pixel-lock
  restoration (status stays `implemented`).
- `spec/proposals/index.md` — SPRITE-008 status column matches the proposal document.
- `tests/goldens/hyottoko/`, `tests/goldens/gopher-01/`, `tests/goldens/gopher-02/` — manifests gain the `margin`
  object; hyottoko cell goldens regenerate against margin-corrected output.
- `tests/test_hyottoko_golden.py` — pixel-lock and real-sha256 manifest assertions restored.

## Acceptance Criteria

- [ ] `src/sprite_unsheet/geometry.py` exposes `detect_margins` and `slice_cells` accepts an explicit margin; unit
  tests cover zero-margin, asymmetric-margin, explicit-override, and too-small-inner-region cases.
- [ ] `src/sprite_unsheet/cli.py` accepts `--margin TOP RIGHT BOTTOM LEFT` and rejects partial forms; absent flag
  resolves to detected margins.
- [ ] `manifest.json` carries a top-level `margin` object with `top`/`right`/`bottom`/`left` ints and `source`
  (`"detected"` or `"explicit"`); golden manifests for all three fixtures reflect the new field.
- [ ] Margin-overlay PNGs and corrected hyottoko strips have been produced and the user has confirmed both via a
  full-sheet eyeball pass; verdict and any SPRITE-009 follow-up decision recorded in this document.
- [ ] `tests/test_hyottoko_golden.py` pixel-lock and real-sha256 manifest assertions restored; transitional docstring
  removed.
- [ ] Hyottoko and gopher-01 goldens regenerated; `make test` and `make lint` pass without `--update-golden`.
- [ ] SPRITE-008 status is `implemented` and the proposal index reflects it; SPRITE-007 Decision Log records the
  pixel-lock restoration.
