# Phase 7: Foreground bleed mitigation

**Goal**: Apply the staged mitigation from SPRITE-006 to eliminate destructive flood-fill bleed on cells with bright
non-red highlights.
**Status**: IN PROGRESS
**Complexity**: LOW
**Dependencies**: Phase 5, Phase 6

## Scope

Implements: SPRITE-006.

## Problem Statement

`masking.flood_fill_mask` runs an 8-connectivity corner flood-fill in CIE Lab space with `--bg-tolerance=24`. On
`examples/hyottoko.png`, four cells exhibit destructive foreground bleed where the flood-fill traverses a bright
non-red highlight (white teeth/tears, yellow stars, the HOT flame's near-white core) and consumes large parts of the
red character body: HOT (`r4c0`), GRINNING (`r0c3`), LAUGHING (`r0c5`), STAR-EYES (`r5c2`). The Phase 5 goldens lock
this broken output as the regression contract. SPRITE-006 settled a staged mitigation: ship 4-connectivity first; fall
back to also tightening the `--bg-tolerance` default if 4-connectivity alone leaves residual bleed; defer per-cell
sidecar overrides and a foreground-similarity guard as escape hatches if both tiers fail.

## Design Decisions

All design decisions settled in SPRITE-006 (staged plan: Tier 1 = 4-connectivity; Tier 2 = also lower
`--bg-tolerance`, candidate values `16` then `12`; Options 3/4 deferred to a follow-up proposal if both tiers fail).
This phase carries them out.

## Milestones

| Milestone | Description | Status |
|-----------|-------------|--------|
| 7.1 | Apply Tier 1 (4-connectivity); verify against fixtures; regenerate goldens | DONE |
| 7.2 | Apply Tier 2 (tighten `--bg-tolerance` default) if Tier 1 acceptance not met | DONE (Tier 1 sufficed; Tier 2 not required) |
| 7.3 | Update SPRITE-001 deferral note; advance SPRITE-006 to `implemented` | NOT STARTED |

### Milestone 7.1: Apply Tier 1 (4-connectivity); verify against fixtures; regenerate goldens

Tasks:

- Change the connectivity flag in `src/sprite_unsheet/masking.py:63` from `flags = 8 | (255 << 8) |
  cv2.FLOODFILL_MASK_ONLY` to `flags = 4 | (255 << 8) | cv2.FLOODFILL_MASK_ONLY`.
- Run the pipeline against `examples/hyottoko.png`, `examples/gopher-01.png`, and `examples/gopher-02.png` into a
  scratch directory. Visually inspect the four affected cells on hyottoko (HOT `r4c0`, GRINNING `r0c3`, LAUGHING
  `r0c5`, STAR-EYES `r5c2`); they must improve. Visually inspect the rest of each sheet; nothing else may visibly
  regress. The named under-fill risk from SPRITE-001 is the dotted-texture fringe near outer cells — pay particular
  attention there.
- If acceptance is met: regenerate goldens via `uv run pytest --update-golden tests/test_hyottoko_golden.py
  tests/test_gopher_01_golden.py` and commit the resulting `tests/goldens/hyottoko/`, `tests/goldens/gopher-01/`
  updates (only the diverged fixtures need regeneration; the synthetic alpha fixture does not run flood-fill). Run
  `make test` and confirm the goldens pass without `--update-golden`. Mark Milestone 7.2 DONE with a note that Tier 1
  sufficed.
- If acceptance is not met: leave the 4-connectivity change in place and proceed to Milestone 7.2.

### Milestone 7.2: Apply Tier 2 if Tier 1 acceptance not met

Tasks (skipped if Milestone 7.1 already met acceptance):

- Lower the `--bg-tolerance` default in `src/sprite_unsheet/cli.py:105`. Initial candidate: `16`. Run the same
  pipeline + visual-inspection sweep as Milestone 7.1; if acceptance still fails, try `12`.
- If both `16` and `12` fail acceptance, stop. File a follow-up proposal covering Options 3 (per-cell sidecar
  overrides) and 4 (foreground-similarity guard) from SPRITE-006. Do not expand scope mid-phase.
- Update the `--bg-tolerance` help text in `cli.py` if the wording references the prior default value.
- Update any unit tests in `tests/test_masking.py` that hard-code `bg_tolerance=24` if the new default changes their
  assumptions; do not change the test parameter values themselves unless they are testing the default specifically.
- Once acceptance is met, regenerate goldens (same command as Milestone 7.1) and run `make test`.

### Milestone 7.3: Update SPRITE-001 deferral note; advance SPRITE-006 to `implemented`

Tasks:

- Add a Decision Log entry to `spec/proposals/SPRITE-001-sprite-unsheet-cli.md` recording that the
  §"Foreground-on-foreground risk" deferral closed via SPRITE-006 with the chosen mitigation (Tier 1 only, or Tier 1 +
  Tier 2 with the final `--bg-tolerance` default value). Do not edit the body of SPRITE-001; status stays
  `implemented`.
- Mark SPRITE-006's Milestones section entries as done. Add a Decision Log entry recording phase completion and the
  final tier applied. Advance SPRITE-006 status from `scheduled` to `implemented`.
- Update `spec/proposals/index.md`: SPRITE-006 status column → `implemented`.
- Update `spec/phases/index.md`: Phase 7 status → `COMPLETE`, progress → `3/3`.

## Tracking Artifacts

- `spec/phases/index.md` — phase row goes `PLANNED` → `IN PROGRESS` at Milestone 7.1 start; flips to `COMPLETE` after
  Milestone 7.3. Progress increments per milestone close.
- `spec/phases/phase-7-foreground-bleed-mitigation.md` (this file) — milestone status updates as work progresses.
- `spec/proposals/SPRITE-006-foreground-bleed-defect.md` — Milestones section status updates; Decision Log entries on
  phase start, Tier-1 verification result, and phase close; status flips `scheduled` → `implemented` at phase close.
- `spec/proposals/SPRITE-001-sprite-unsheet-cli.md` — Decision Log entry for the foreground-bleed deferral closure
  (status stays `implemented`; body intact as historical record).
- `spec/proposals/index.md` — SPRITE-006 status column matches the proposal document.
- `tests/goldens/hyottoko/`, `tests/goldens/gopher-01/` — regenerated to reflect post-mitigation pipeline output.

## Acceptance Criteria

- [ ] `src/sprite_unsheet/masking.py` uses 4-connectivity for the corner flood-fill.
- [ ] If Tier 2 was needed, `src/sprite_unsheet/cli.py` `--bg-tolerance` default reflects the chosen tightened value
  and any related help text or tests are updated.
- [ ] Pipeline output on `examples/hyottoko.png` shows the four affected cells (HOT `r4c0`, GRINNING `r0c3`, LAUGHING
  `r0c5`, STAR-EYES `r5c2`) intact; no other cell visibly regressed; the dotted-texture-fringe under-fill risk has
  been checked.
- [ ] Pipeline output on `examples/gopher-01.png` and `examples/gopher-02.png` shows no visible regressions.
- [ ] Affected goldens regenerated; `make test` passes without `--update-golden`.
- [ ] SPRITE-001 §"Foreground-on-foreground risk" deferral closure recorded in its Decision Log.
- [ ] SPRITE-006 status is `implemented` and the proposal index reflects it.
