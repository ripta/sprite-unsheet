# Phase 4: Synthetic alpha-bearing fixture

**Goal**: Commit a synthetic alpha-bearing PNG under `tests/fixtures/` so the alpha-pass keying branch has end-to-end
fixture coverage that the real gophers can't provide. **Status**: PLANNED **Complexity**: LOW **Dependencies**: Phase 1

## Scope

Implements: SPRITE-003.

## Problem Statement

SPRITE-001's "one golden per code path" promise needs a fixture that exercises the alpha-pass keying branch end-to-end.
The real gopher fixtures ship as RGBA with alpha=255 everywhere, so they auto-resolve to `color`, leaving the alpha
branch without fixture coverage. Re-sourcing the gophers was rejected upstream as a chicken-and-egg loop that would lock
the algorithm's own output as input. A hand-built synthetic PNG, committed once as static bytes, gives the alpha branch
a stable fixture without external asset dependencies.

## Design Decisions

All design decisions settled in SPRITE-003. The auto heuristic is unchanged; this phase only adds the fixture.

## Milestones

| Milestone | Description | Status |
|-----------|-------------|--------|
| 4.1 | Add synthetic alpha-bearing fixture under `tests/fixtures/` | NOT STARTED |
| 4.2 | Update SPRITE-001 testing-strategy notes to reflect the fixture split | NOT STARTED |

### Milestone 4.1: Add synthetic alpha-bearing fixture under `tests/fixtures/`

Tasks:

- Hand-build a small RGBA grid PNG with PIL where the background pixels have `alpha=0` and a recognizable foreground
  glyph in each cell has `alpha=255`. Use a small grid (e.g., 2×2 or 3×3) with a stable, readable colorway so per-cell
  pixel digests stay legible in goldens.
- Save the PNG bytes once and commit the file under `tests/fixtures/`. Choose the filename as part of this milestone.
- Verify by running `uv run sprite-unsheet tests/fixtures/<name>.png --rows R --cols C --out /tmp/synth/` that the
  pipeline auto-resolves to `keying=alpha` and produces the expected number of cell PNGs.

### Milestone 4.2: Update SPRITE-001 testing-strategy notes

Tasks:

- Update SPRITE-001's testing-strategy section to reflect the new fixture split: real gophers cover the color branch;
  the synthetic fixture covers the alpha branch.
- Add a Decision Log entry on SPRITE-001 noting the supersession of the original "gopher-01 covers alpha" assignment.
  This is a doc edit; SPRITE-001 stays `implemented`.

## Tracking Artifacts

- `spec/phases/index.md` — phase row goes `PLANNED` → `IN PROGRESS` at Milestone 4.1 start; flips to `COMPLETE` after
  Milestone 4.2.
- `spec/phases/phase-4-synthetic-alpha-fixture.md` (this file).
- `spec/proposals/SPRITE-003-keying-auto-detection.md` — status flips to `implemented` at phase close; decision log gets
  an entry.
- `spec/proposals/SPRITE-001-sprite-unsheet-cli.md` — testing-strategy section updated; Decision Log entry added.
- `spec/proposals/index.md` — SPRITE-003 status column matches the proposal document.

## Acceptance Criteria

- [ ] A new file under `tests/fixtures/` is a valid RGBA PNG with non-uniform alpha that the pipeline auto-resolves to
  `keying=alpha`.
- [ ] SPRITE-001's testing-strategy section reflects the new fixture split with a Decision Log entry.
- [ ] `make fmt lint test` passes.
- [ ] SPRITE-003 status is `implemented` and the proposal index reflects it.
