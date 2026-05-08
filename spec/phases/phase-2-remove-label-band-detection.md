# Phase 2: Remove projective label-band detection

**Goal**: Replace `geometry.detect_label_fraction` with a constant default so labeled-band sizing stops producing
high-confidence wrong answers. **Status**: PLANNED **Complexity**: LOW **Dependencies**: Phase 1

## Scope

Implements: SPRITE-002.

## Problem Statement

`geometry.detect_label_fraction` produces wrong, high-confidence label-band fractions on every reference fixture:
hyottoko gets 0.03 against a true 0.22, and the gophers get 0.39/0.48 against "no band at all." The downstream cost is
garbage OCR slugs on hyottoko and pseudo-bands routed through OCR on the gophers, both of which block locking pipeline
output as goldens.

## Design Decisions

All design decisions settled in SPRITE-002. This phase implements them; no new decisions are made here.

## Milestones

| Milestone | Description | Status |
|-----------|-------------|--------|
| 2.1 | Remove `geometry.detect_label_fraction` and its unit tests | DONE |
| 2.2 | Update CLI orchestration to use the constant default | NOT STARTED |

### Milestone 2.1: Remove `geometry.detect_label_fraction` and its unit tests

Tasks:

- Delete `detect_label_fraction` from `src/sprite_unsheet/geometry.py`.
- Delete its unit tests from the geometry test module.
- Run `make fmt lint test` to confirm the rest of the test suite still passes.
- Mark milestone `DONE` in the milestone table and `spec/phases/index.md`.

### Milestone 2.2: Update CLI orchestration to use the constant default

Tasks:

- In `src/sprite_unsheet/cli.py`, remove the call into `detect_label_fraction`. The label fraction becomes
  `args.label_fraction` if explicitly set, else the constant `0.22`.
- Confirm `--label-fraction` continues to override the default.
- Manually verify against the reference fixtures that hyottoko OCRs against a sane ~22% strip and the gophers no longer
  route their pseudo-bands through detection. Goldens are not regenerated here; SPRITE-005 owns that.
- Run `make fmt lint test`.
- Mark milestone `DONE`.

## Tracking Artifacts

- `spec/phases/index.md` — phase row goes `PLANNED` → `IN PROGRESS` at Milestone 2.1 start; flips to `COMPLETE` after
  Milestone 2.2.
- `spec/phases/phase-2-remove-label-band-detection.md` (this file) — milestone statuses kept in sync with the index.
- `spec/proposals/SPRITE-002-label-fraction-detection.md` — status flips to `implemented` at phase close; decision log
  gets an entry.
- `spec/proposals/index.md` — SPRITE-002 status column matches the proposal document.

## Acceptance Criteria

- [ ] `geometry.detect_label_fraction` no longer exists in the codebase.
- [ ] `cli.py` no longer references projective detection; the label fraction is `--label-fraction` if set, else `0.22`.
- [ ] `make fmt lint test` passes.
- [ ] SPRITE-002 status is `implemented` and the proposal index reflects it.
