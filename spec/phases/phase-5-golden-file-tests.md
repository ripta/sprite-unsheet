# Phase 5: Golden-file tests

**Goal**: Lock pipeline output against the reference fixtures and the synthetic alpha fixture as committed goldens.
**Status**: PLANNED
**Complexity**: MEDIUM
**Dependencies**: Phase 1, Phase 2, Phase 3, Phase 4

## Scope

Implements: SPRITE-005 milestone 1 (golden-file tests). The empirical-review milestone is carried by Phase 6.

## Problem Statement

Without committed goldens, regressions in the pipeline surface only as visual diffs that someone has to notice.
SPRITE-005 specifies a four-fixture coverage split: pixel-locked goldens for `hyottoko.png` (labeled + color),
`gopher-01.png` (unlabeled + color), and the synthetic alpha fixture (unlabeled + alpha); a schema-only smoke test for
`gopher-02.png`. The reusable scaffolding (`tests/conftest.py` `--update-golden` flag, `tests/golden_helpers.py`)
already exists from the first attempt; this phase fills it in.

## Design Decisions

All design decisions settled in SPRITE-005 (per-fixture test files; `source.sha256` normalized to `"<sha256>"` and
asserted separately; reuse existing scaffolding). This phase implements them.

## Milestones

| Milestone | Description | Status |
|-----------|-------------|--------|
| 5.1 | Pixel-locked golden for `hyottoko.png` (labeled + color) | NOT STARTED |
| 5.2 | Pixel-locked golden for `gopher-01.png` (unlabeled + color) | NOT STARTED |
| 5.3 | Pixel-locked golden for the synthetic alpha fixture (unlabeled + alpha) | NOT STARTED |
| 5.4 | Schema-only smoke test for `gopher-02.png` | NOT STARTED |

### Milestone 5.1: Pixel-locked golden for `hyottoko.png`

Tasks:

- Create `tests/test_hyottoko_golden.py` using the `assert_pixel_locked_golden` helper.
- Generate goldens via `uv run pytest --update-golden tests/test_hyottoko_golden.py` and commit the result under
  `tests/goldens/hyottoko/`.
- Run `make test` and confirm the golden passes without `--update-golden`.

### Milestone 5.2: Pixel-locked golden for `gopher-01.png`

Tasks:

- Create `tests/test_gopher_01_golden.py` using the same helper, asserting the auto-resolution lands on
  `keying=color, labels=off`.
- Generate goldens and commit under `tests/goldens/gopher-01/`.
- Run `make test`.

### Milestone 5.3: Pixel-locked golden for the synthetic alpha fixture

Tasks:

- Create `tests/test_synthetic_alpha_golden.py` against the SPRITE-003 fixture under `tests/fixtures/`. Assert
  auto-resolution lands on `keying=alpha`.
- Generate goldens and commit under `tests/goldens/<fixture-name>/`.
- Run `make test`.

### Milestone 5.4: Schema-only smoke test for `gopher-02.png`

Tasks:

- Create `tests/test_gopher_02_smoke.py` that runs the pipeline end-to-end and asserts: exit code 0, expected file count
  (35 PNGs + `manifest.json`), manifest is valid JSON with the expected top-level keys. No per-cell pixel digest
  assertions.
- Run `make test`.

## Tracking Artifacts

- `spec/phases/index.md` — phase row goes `PLANNED` → `IN PROGRESS` at Milestone 5.1 start; flips to `COMPLETE` after
  Milestone 5.4.
- `spec/phases/phase-5-golden-file-tests.md` (this file).
- `spec/proposals/SPRITE-005-pipeline-validation.md` — milestone-1 portion marked done in the proposal's Milestones
  section; status remains `scheduled` until Phase 6 also closes; decision log gets an entry.
- `spec/proposals/index.md` — SPRITE-005 status column matches the proposal document.

## Acceptance Criteria

- [ ] Pixel-locked goldens exist and pass for `hyottoko.png`, `gopher-01.png`, and the synthetic alpha fixture.
- [ ] A schema-only smoke test exists and passes for `gopher-02.png`.
- [ ] `make test` passes without `--update-golden`.
