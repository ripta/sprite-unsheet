# Phase 3: Count-based OCR auto-resolution and slug shape filter

**Goal**: Replace the single-positive auto-resolution trigger with a count floor and reject sub-length-3 slugs so noise
hits stop flipping unlabeled sheets to labeled. **Status**: PLANNED **Complexity**: LOW **Dependencies**: Phase 1, Phase
2

## Scope

Implements: SPRITE-004.

## Problem Statement

`ocr.resolve_labels_mode("auto", ...)` flips the entire sheet to `labels="on"` if any single cell crosses
`--ocr-min-confidence`. Empirically the gopher fixtures produce 4–5 spurious above-threshold OCR hits per sheet, so a
sheet that should resolve `off` resolves `on` and emits nonsense slug filenames for a handful of cells. SPRITE-002
reduces but does not eliminate the noise floor; the trigger and the slug shape filter together push the gopher sheets
cleanly below the auto-on threshold.

## Design Decisions

All design decisions settled in SPRITE-004 (count-based trigger at `>= max(3, ceil(0.10 * N_cells))`; reject sanitized
slugs shorter than 3 characters; off-path filenames unchanged). This phase implements them.

## Milestones

| Milestone | Description | Status |
|-----------|-------------|--------|
| 3.1 | Implement count-based trigger and slug shape filter in `ocr.py` | NOT STARTED |
| 3.2 | Unit tests for the new trigger and filter | NOT STARTED |
| 3.3 | Verify auto-resolution against reference fixtures | NOT STARTED |

### Milestone 3.1: Implement count-based trigger and slug shape filter

Tasks:

- In `src/sprite_unsheet/ocr.py`, modify `sanitize_label` so a sanitized slug shorter than 3 characters returns the same
  "no slug" sentinel as the empty-after-sanitize path. Length-3 minimum applies uniformly under `--labels=on` and
  `--labels=auto`.
- Replace the single-positive trigger in `resolve_labels_mode` with
  `count_above_threshold >= max(3, ceil(0.10 * N_cells))`, where `count_above_threshold` is the number of cells whose
  OCR confidence meets `--ocr-min-confidence` *and* whose sanitized slug survives the length-3 filter.
- Run `make fmt lint`.

### Milestone 3.2: Unit tests for the new trigger and filter

Tasks:

- In the existing OCR test module:
  - Add a case where exactly one cell crosses the confidence threshold but the slug is sub-length-3; assert auto
    resolves to `off`.
  - Add a case at the small-sheet boundary where the count floor is the fixed minimum of 3.
  - Add a case at the large-sheet boundary where the count floor is `ceil(0.10 * N_cells)`.
  - Add a `sanitize_label` case rejecting a length-2 slug.
- Run `make fmt lint test`.

### Milestone 3.3: Verify auto-resolution against reference fixtures

Tasks:

- Re-run the pipeline against `examples/gopher-01.png`, `examples/gopher-02.png`, and `examples/hyottoko.png` with
  `--labels=auto`.
- Confirm both gopher fixtures resolve to `off` and `hyottoko.png` resolves to `on`.
- Inspect any borderline slugs on hyottoko to confirm the length-3 filter does not eat legitimate labels. Goldens are
  not regenerated here; SPRITE-005 owns that.
- Mark milestone `DONE`.

## Tracking Artifacts

- `spec/phases/index.md` — phase row goes `PLANNED` → `IN PROGRESS` at Milestone 3.1 start; flips to `COMPLETE` after
  Milestone 3.3.
- `spec/phases/phase-3-ocr-count-floor.md` (this file) — milestone statuses kept in sync with the index.
- `spec/proposals/SPRITE-004-ocr-noise-threshold.md` — status flips to `implemented` at phase close; decision log gets
  an entry.
- `spec/proposals/index.md` — SPRITE-004 status column matches the proposal document.

## Acceptance Criteria

- [ ] `sanitize_label` rejects sanitized slugs shorter than 3 characters.
- [ ] `resolve_labels_mode("auto", ...)` uses the `>= max(3, ceil(0.10 * N_cells))` count floor.
- [ ] `make fmt lint test` passes.
- [ ] Both gopher fixtures resolve to `labels=off`; `hyottoko.png` resolves to `labels=on`.
- [ ] SPRITE-004 status is `implemented` and the proposal index reflects it.
