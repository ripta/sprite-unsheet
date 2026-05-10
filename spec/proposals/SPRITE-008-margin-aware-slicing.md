# SPRITE-008: Margin-aware sprite-sheet slicing

**Status:** implemented
**Created:** 2026-05-09
**Updated:** 2026-05-09

## Dependencies

- SPRITE-001 (originating slicing pipeline; `geometry.slice_cells`
  treats the sheet as edge-to-edge with no margin support).
- SPRITE-007 (preceding work that downgraded the hyottoko pixel-lock
  test transitionally; this proposal re-introduces the pixel-lock with
  margin-corrected output).

## Summary

Teach `src/sprite_unsheet/geometry.py` to detect and respect margins
around the cell grid. Auto-detect by default by scanning rows and
columns from each edge for the first run that diverges from the
top-left corner pixel; allow a four-int `--margin TOP RIGHT BOTTOM
LEFT` CLI override that bypasses detection. Record the resolved margin
values in the manifest so the regression contract notices margin
changes. Re-introduce the hyottoko pixel-lock test transitionally
downgraded under SPRITE-007 and re-lock the hyottoko goldens against
the corrected output.

## Motivation

`examples/hyottoko.png` has a 13px top and 19px left margin around the
6×10 cell grid; `examples/gopher-02.png` has a 4px top margin.
`geometry.slice_cells` (geometry.py:32-39) computes cell bounds by
floor-dividing the full sheet dimensions by the row/column counts,
which silently includes margin pixels in the row 0 and column 0 cells
and accumulates a per-row drift across the rest. Reproduction:

```sh
uv run sprite-unsheet examples/hyottoko.png --rows 6 --cols 10 --out /tmp/h
```

`/tmp/h/cell_r0c0.png` (HAPPY) is missing the top of the head; the
clipping decreases monotonically until row 5, where the drift has
shrunk to ~3px and cells look correctly framed. The defect was
masked during SPRITE-005 / Phase 7 because the empirical review
focused on a small set of cells and on flood-fill behavior, not on
sheet geometry.

The defect class is independent of SPRITE-006/007's flood-fill
problem: it would be present at any `--bg-tolerance` value, on every
run against any margined sheet. SPRITE-007 explicitly carves the
hyottoko golden re-lock out of its scope to avoid laundering bytes
generated from miscentered cells; this proposal closes that loop.

## Empirical measurement

`scripts/inspect_margins.py` runs the same heuristic this proposal
ships and prints per-fixture margin values plus an annotated overlay
PNG under `tmp/inspect-margins/` showing the detected margin
rectangle in red and the implied cell grid in green. Findings:

| Fixture | Sheet size | Top | Right | Bottom | Left |
|---------|------------|-----|-------|--------|------|
| gopher-01 | 1210×864 | 0 | 0 | 0 | 0 |
| gopher-02 | 1210×864 | 4 | 0 | 0 | 0 |
| hyottoko | 1408×768 | 13 | 10 | 3 | 19 |

The hyottoko overlay confirms the green grid lines fall inside the
sheet's inter-cell rules (visible 2px gray ridges between cells), and
each head sits centered inside its detected cell. The gopher-02
overlay shows the 4px top band is uniform white pixels with no sprite
content, so the detection is not noise.

The hyottoko right and bottom margins were originally measured at
`0/0` because a single anomalous edge pixel at `(767, 1407)` tripped
the initial `any()`-based criterion. The eyeball pass during Phase 9.4
caught this; the heuristic was refined to require at least
`MIN_CONTENT_PIXELS = 2` anomalous pixels per row/column. See the
Decision Log entry below.

## Design Decisions (Settled)

### Margin detection heuristic

**Decision:** Scan from each edge for the first row/column where at
least `MIN_CONTENT_PIXELS = 2` pixels diverge from the top-left corner
pixel by more than 15 per RGB channel. The four offsets become the
resolved margins. Run when no `--margin` override is provided.

**Rationale:** The three reference fixtures all have a uniform-color
border region around the grid (off-white on the gophers, dark-dotted
on hyottoko). The corner-divergence scan recovers the true margin
in all three cases, including the boundary case (`gopher-01` returns
zero margins because there is no border). The 15-per-channel
threshold tolerates antialiasing and JPEG-style noise without admitting
sprite content; gopher-02's first 4 rows have a maximum channel
divergence of 11, while row 4 jumps to 123. The 2-pixel count floor
filters single anomalous edge pixels: hyottoko has one such pixel at
`(767, 1407)` that the initial `any()`-based criterion mistook for
sheet content, dragging the detected right and bottom margins to
zero. A more sophisticated detector (e.g., longest run of
background-matching rows, or projection-based grid finding) is
unnecessary at the current fixture count and would expand the spec
surface without empirical justification.

### CLI override

**Decision:** Add `--margin TOP RIGHT BOTTOM LEFT` to
`src/sprite_unsheet/cli.py`. All four integers are required when the
flag is given; there is no implicit broadcast (no `--margin 5` form).
When the flag is absent, the auto-detect heuristic runs.

**Rationale:** The auto-detect handles the three current fixtures,
but a sheet with sprite content that touches the edge — or with a
non-uniform border — will trip the heuristic. The explicit four-int
override is the smallest escape hatch and matches the existing
`--rows`/`--cols`/`--bg-tolerance` flag-as-override pattern. Requiring
all four integers avoids a precedence ambiguity where a single value
could mean "uniform" or "top only"; the user types the four numbers
they want.

### Manifest field

**Decision:** Add a top-level `margin` object to `manifest.json` with
four integer fields (`top`, `right`, `bottom`, `left`) and a `source`
field whose value is `"detected"` or `"explicit"`. Update
`tests/goldens/*/manifest.json` golden bytes accordingly.

**Rationale:** The regression contract should detect margin changes
in either direction (an auto-detect heuristic shift, or a fixture
swap that changes the true margin). Recording both the resolved
values and their source distinguishes detection drift from operator
input. Manifest schema additions are cheap; existing readers ignore
unknown fields.

### Cell `source_bbox` semantics

**Decision:** `source_bbox` continues to refer to coordinates in the
*original sheet image*, not the inner cropped region. The bbox
computation just uses the new origin and stride.

**Rationale:** The bbox is documented as the source rectangle the
cell was carved from; preserving sheet coordinates lets users locate
a cell back in the input. Switching to inner-region coordinates
would break that contract for no gain.

### Gutters out of scope

**Decision:** Inter-cell gutters (the 2px gray rules visible between
hyottoko cells) are not handled by this proposal. After SPRITE-008
ships, if the residual bright edge on hyottoko cells looks visually
unacceptable, file a follow-up SPRITE-009 covering gutter detection
and inset.

**Rationale:** Margins and gutters look like the same problem from
the outside but require different detection strategies (margins:
edge-region uniformity; gutters: periodic-stripe detection at known
stride). Conflating them would expand SPRITE-008's design surface;
deferring lets the gutter question close cleanly with empirical data
on whether the bright edge actually matters in practice.

**How to apply:** SPRITE-008's eyeball milestone explicitly checks
whether the residual bright edge is acceptable. The user's verdict
during that milestone is the revisit hook for whether SPRITE-009 is
needed.

## Design Decisions (Open)

None.

## Milestones

Scheduled into Phase 9 (`spec/phases/phase-9-margin-aware-slicing.md`)
and mirrored 1:1 into that phase document:

1. Add `detect_margins` to `src/sprite_unsheet/geometry.py` using the
   corner-divergence heuristic. Update `slice_cells` to take an
   explicit margin and slice within `(left, top, width-right,
   height-bottom)`. Keep `source_bbox` in original-sheet coordinates.
   Add unit tests covering: zero-margin fixture, asymmetric-margin
   fixture, explicit-margin override, and an edge case where the
   inner region is too small for the requested grid
   (complete 2026-05-09).
2. Wire the `--margin TOP RIGHT BOTTOM LEFT` flag into
   `src/sprite_unsheet/cli.py`. Resolve to detected margins when the
   flag is absent. Pass the resolved tuple plus its `source`
   ("detected" | "explicit") to the manifest builder
   (complete 2026-05-09).
3. Extend `src/sprite_unsheet/manifest.py` with the `margin` object
   (four ints + source). Update the manifest golden bytes for all
   three fixtures (complete 2026-05-09).
4. Run `uv run python scripts/inspect_margins.py` and the bleed sweep
   (`uv run python scripts/bleed_sweep.py`) and produce overlay PNGs
   plus per-cell strips under `tmp/`. Hand the artifacts to the user
   for an eyeball pass against (a) the detected margins on all three
   fixtures via the overlays, and (b) the corrected hyottoko cell
   crops via the strips. Record the user's verdict — including
   whether the residual gutter ridge warrants filing SPRITE-009 — in
   the phase document. Then re-introduce
   `tests/test_hyottoko_golden.py`'s pixel-lock assertions (reverse
   the SPRITE-007 transitional downgrade) and regenerate goldens via
   `uv run pytest --update-golden tests/test_hyottoko_golden.py
   tests/test_gopher_01_golden.py`. Re-run `make test` and
   `make lint` without `--update-golden` (complete 2026-05-09).
5. Mark SPRITE-008 as `implemented`. Append a Decision Log entry to
   SPRITE-007 recording the hyottoko pixel-lock restoration. Update
   `spec/proposals/index.md` and `spec/phases/index.md`
   (complete 2026-05-09).

## Decision Log

- 2026-05-09: Proposal created in `draft` status. Filed after the
  SPRITE-007 sweep review surfaced the hyottoko slicing defect.
  Heuristic settled at corner-divergence scan with threshold 15 per
  channel; CLI override settled at four required ints; gutters
  explicitly out of scope with the SPRITE-008 eyeball milestone as
  the revisit hook for whether SPRITE-009 needs to exist.
- 2026-05-09: Advanced from `draft` to `accepted` after design
  review; no open questions remained.
- 2026-05-09: Scheduled into Phase 9
  (`spec/phases/phase-9-margin-aware-slicing.md`). Status advanced
  from `accepted` to `scheduled`. The phase mirrors the five milestones
  above 1:1 and depends on Phase 8 (SPRITE-007), which holds the
  hyottoko pixel-lock in transitional smoke-only state until this phase
  restores it.
- 2026-05-09: Heuristic refined during Phase 9.4 eyeball pass. The
  initial "any pixel diverges" criterion was tripped on hyottoko by a
  single anomalous edge pixel at `(767, 1407)` (RGB `[50, 49, 47]` vs
  corner `[30, 32, 31]`, divergence 20), which collapsed the detected
  right and bottom margins to `0` despite a visible right-edge
  background band on rows 1–2. The detector now requires
  `MIN_CONTENT_PIXELS = 2` anomalous pixels per row/column. Detected
  margins after the refinement: gopher-01 `0/0/0/0`, gopher-02
  `4/0/0/0`, hyottoko `13/10/3/19`. Threshold and overall shape of the
  heuristic are unchanged.
- 2026-05-09: Phase 9 closed COMPLETE. `detect_margins` plus the CLI
  `--margin TOP RIGHT BOTTOM LEFT` override, the manifest `margin`
  object, and the hyottoko pixel-lock restoration all landed; the
  detector heuristic was tightened mid-phase to require
  `MIN_CONTENT_PIXELS = 2` (logged in the entry above). The Phase 9.4
  full-sheet eyeball pass found no residual gutter ridge on hyottoko,
  so SPRITE-009 is not being filed and the gutter follow-up is closed
  out. Status advanced from `scheduled` to `implemented`.

## References

- SPRITE-007 §"Scope of golden re-lock" — the matching scope-out
  decision that defers hyottoko's pixel-lock to this proposal.
- SPRITE-001 — original slicing pipeline; this proposal extends
  `geometry.slice_cells` without changing its public contract for
  callers that pass zero margins.
- `src/sprite_unsheet/geometry.py:20-39` — the slicing implementation
  to be extended.
- `src/sprite_unsheet/cli.py` — the entry point that needs the new
  flag and the margin resolution call.
- `src/sprite_unsheet/manifest.py` — the manifest builder to be
  extended with the `margin` object.
- `scripts/inspect_margins.py` — the diagnostic that reproduces this
  proposal's heuristic for verification; output under
  `tmp/inspect-margins/`.
- `scripts/bleed_sweep.py` — the strip generator used during the
  eyeball milestone for the corrected hyottoko cells.
- `tests/test_hyottoko_golden.py` — the pixel-lock test to be
  re-introduced.
- `tests/goldens/hyottoko/`, `tests/goldens/gopher-02/` — manifest
  golden bytes to be updated for the new `margin` field.
