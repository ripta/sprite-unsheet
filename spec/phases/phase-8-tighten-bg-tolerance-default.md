# Phase 8: Tighten `--bg-tolerance` default

**Goal**: Ship SPRITE-006's Tier 2 (lower the `--bg-tolerance` default; final value `8`, revised down from `12`
under Milestone 8.3's full-sheet eyeball pass) and re-lock the gopher-01 goldens against the new default;
transitionally downgrade the hyottoko pixel-lock so the bleed fix can ship without laundering miscentered bytes.
**Status**: IN PROGRESS
**Complexity**: LOW
**Dependencies**: Phase 7

## Scope

Implements: SPRITE-007.

## Problem Statement

Phase 7 closed after Tier 1 (4-connectivity) on the claim "Tier 1 sufficed; Tier 2 not applied." An empirical sweep
across all three reference fixtures contradicts that closeout: gopher-01 cells `r0c0`/`r0c1`/`r0c2`, gopher-02 cells
including `r0c3` (drool) and `r4c3` (ice cube), and HOT (`r4c0`) — the headline SPRITE-006 case — all still exhibit
destructive flood-fill bleed at the shipped default of `24`. The Phase 5 goldens encode the broken bytes as the
regression contract. SPRITE-007 lowers the default; the value first settled at `12` based on the swept range, then
revised down to `8` under Milestone 8.3's full-sheet eyeball pass when three gopher-01 cells absent from the original
sweep table (`r1c2`, `r2c3`, `r2c4`) were observed exhibiting destructive bleed at `tol=12`.

The hyottoko sheet has a separately-discovered slicing defect (a 13px top and 19px left margin that
`geometry.slice_cells` ignores) that is out of scope here. Re-locking hyottoko at the new default against miscentered
cells would launder broken bytes into the contract, which is the exact mistake this phase exists to correct. The
hyottoko re-lock is deferred to Phase 9 (SPRITE-008); during the window, hyottoko's pixel-lock test is downgraded to
a smoke check.

## Design Decisions

All design decisions settled in SPRITE-007 (default value `8`, revised down from `12` under Milestone 8.3's
full-sheet eyeball pass; help-text update; gopher-01-only re-lock; hyottoko test transitionally downgraded;
full-sheet visual scan required before re-locking). This phase carries them out.

## Milestones

| Milestone | Description | Status |
|-----------|-------------|--------|
| 8.1 | Lower the `--bg-tolerance` default from `24` to `8` | DONE |
| 8.2 | Downgrade `tests/test_hyottoko_golden.py` to a smoke check | DONE |
| 8.3 | Sweep, eyeball pass, regenerate gopher-01 goldens | DONE |
| 8.4 | Update proposals and indexes; advance SPRITE-007 to `implemented` | NOT STARTED |

### Milestone 8.1: Lower the `--bg-tolerance` default from `24` to `8`

Tasks:

- Change the `--bg-tolerance` default in `src/sprite_unsheet/cli.py` from `24` to `8`. Originally executed at value
  `12`; revised down to `8` under Milestone 8.3's eyeball pass when three gopher-01 cells absent from the SPRITE-007
  sweep table (`r1c2`, `r2c3`, `r2c4`) were observed exhibiting destructive bleed at `tol=12`.
- Update the `--bg-tolerance` help text if the wording references the prior default value `24`. Do not introduce new
  flag surface; the existing flag remains the per-run override.
- Update or annotate any `tests/test_masking.py` assertions that hard-code `bg_tolerance=24` only if the default change
  breaks them; do not change the test parameter values themselves unless they are testing the default specifically.

### Milestone 8.2: Downgrade `tests/test_hyottoko_golden.py` to a smoke check

Tasks:

- Drop the `assert_pixel_locked_golden` call and the real-sha256 manifest assertions from
  `tests/test_hyottoko_golden.py`.
- Keep the file count, manifest schema, and labels/keying-mode assertions in place.
- Add a docstring note recording that the pixel-lock is transitionally removed and is re-introduced under SPRITE-008
  (Phase 9).

### Milestone 8.3: Sweep, eyeball pass, regenerate gopher-01 goldens

Tasks:

- Run `uv run python scripts/bleed_sweep.py` and produce the per-cell strips under `tmp/bleed-sweep/`.
- Hand the strips to the user for an eyeball pass against the gopher-01 outputs at the new default. Per the SPRITE-007
  process change, the scan is full-sheet, not just the cells named in the originating defect. Record the user's
  confirmation (or any cells the user wants re-checked) inline in this phase document; null findings ("no surprising
  changes") are recorded explicitly.
- Regenerate gopher-01 goldens via `uv run pytest --update-golden tests/test_gopher_01_golden.py`. Do not regenerate
  hyottoko goldens; that is Phase 9's job.
- Re-run `make test` and `make lint` without `--update-golden` and confirm both pass.

#### Eyeball-pass verdict

Sweep run on 2026-05-09. User performed the full-sheet scan against
`tmp/bleed-sweep/gopher-01-contact.png` plus per-cell strips under
`tmp/bleed-sweep/gopher-01/strips/`.

First pass at `tol=12` flagged:

- `r1c2`, `r2c3`, `r2c4` — destructive bleed at `tol=12` (body removed, only
  the outline surviving). Body intact only at `tol≤8`. Cells were absent from
  the SPRITE-007 sweep table; their actual sweet spot is `tol≤8`. Consequence:
  the SPRITE-007 default-value decision was amended in place from `12` to `8`,
  with a Decision Log entry recording the change and the prior settled
  rationale's gap (an incomplete sweep table).
- `r2c6` — lower body destroyed at `tol=8` (sweet spot `tol≤4`). Accepted as
  a known limitation rather than driving the default to `4`, which would
  worsen perimeter under-fill fringe across all outer cells.

Second pass at `tol=8`: user verdict "Looks good at tol=8 for now". No
additional cells flagged. Goldens proceed to regeneration at `tol=8`.

### Milestone 8.4: Update proposals and indexes; advance SPRITE-007 to `implemented`

Tasks:

- Mark SPRITE-007's Milestones section entries as done. Add a Decision Log entry recording phase completion and the
  final value (`12`). Advance SPRITE-007 status from `scheduled` to `implemented`.
- Append a Decision Log entry to `spec/proposals/SPRITE-006-foreground-bleed-defect.md` recording that Tier 2 shipped
  under SPRITE-007 with final value `12`. Do not edit the body of SPRITE-006; status stays `implemented`.
- Append a Decision Log entry to `spec/proposals/SPRITE-001-sprite-unsheet-cli.md` §"Foreground-on-foreground risk"
  updating the prior closure note to reflect Tier 2 shipping. Status stays `implemented`.
- Update `spec/proposals/index.md`: SPRITE-007 status column → `implemented`.
- Update `spec/phases/index.md`: Phase 8 status → `COMPLETE`, progress → `4/4`.

## Tracking Artifacts

- `spec/phases/index.md` — phase row goes `PLANNED` → `IN PROGRESS` at Milestone 8.1 start; flips to `COMPLETE` after
  Milestone 8.4. Progress increments per milestone close.
- `spec/phases/phase-8-tighten-bg-tolerance-default.md` (this file) — milestone status updates as work progresses; the
  user's eyeball-pass verdict is recorded in Milestone 8.3.
- `spec/proposals/SPRITE-007-tighten-bg-tolerance-default.md` — Milestones section status updates; Decision Log entries
  on phase start and phase close; status flips `scheduled` → `implemented` at phase close.
- `spec/proposals/SPRITE-006-foreground-bleed-defect.md` — Decision Log entry recording Tier 2 shipping under
  SPRITE-007 (status stays `implemented`; body intact as historical record).
- `spec/proposals/SPRITE-001-sprite-unsheet-cli.md` — Decision Log entry updating the foreground-bleed deferral closure
  (status stays `implemented`; body intact as historical record).
- `spec/proposals/index.md` — SPRITE-007 status column matches the proposal document.
- `tests/goldens/gopher-01/` — regenerated to reflect output at the new default.
- `tests/test_hyottoko_golden.py` — transitional smoke-only state; restored under Phase 9.

## Acceptance Criteria

- [ ] `src/sprite_unsheet/cli.py` `--bg-tolerance` default is `12`; help text matches the new default.
- [ ] `tests/test_hyottoko_golden.py` is smoke-only with a docstring pointing at SPRITE-008; pixel-lock and real-sha256
  manifest assertions removed.
- [ ] Bleed-sweep strips have been produced and the user has confirmed the gopher-01 cells at `tol=12` via a full-sheet
  eyeball pass; verdict recorded in this document.
- [ ] `tests/goldens/gopher-01/` regenerated; `make test` and `make lint` pass without `--update-golden`.
- [ ] SPRITE-007 status is `implemented` and the proposal index reflects it.
- [ ] SPRITE-006 and SPRITE-001 Decision Logs record Tier 2 shipping with the final value `12`.
