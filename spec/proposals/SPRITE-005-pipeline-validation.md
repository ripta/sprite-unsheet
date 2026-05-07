# SPRITE-005: Pipeline validation — golden-file tests and empirical review

**Status:** draft
**Created:** 2026-05-06
**Updated:** 2026-05-06

## Dependencies

- SPRITE-002 (label-fraction detection misfires) — implemented
- SPRITE-003 (keying auto-detection misclassifies the gopher fixtures) —
  implemented
- SPRITE-004 (OCR auto-resolution flips on a single noise hit) —
  implemented

All three must be `implemented` before SPRITE-005 can move out of `draft`
into design or schedule. The shape of the goldens depends on what those
proposals decide (e.g., SPRITE-003's "synthetic alpha fixture vs.
re-source the gophers" choice changes which fixture exercises the
alpha-pass branch end-to-end).

## Summary

Lock the `sprite-unsheet` pipeline output against the reference fixtures
with golden-file tests, then run an empirical review of the deferred
decisions from SPRITE-001. This proposal carries the work that was
originally scoped as Phase 1 milestones 6 and 7; it was extracted from
SPRITE-001 after a first attempt at the goldens surfaced three resolution-
stage defects (SPRITE-002, SPRITE-003, SPRITE-004) that needed to be
fixed before locking output as goldens would make sense.

## Motivation

Without committed goldens, regressions in the pipeline surface as
visual diffs that someone has to notice; with them, the regression
breaks `make test`. The empirical review also closes out two deferred
decisions from SPRITE-001 — halo on color-keyed cells and
foreground-on-foreground bleed under 8-connectivity flood-fill — that
are best evaluated against real fixture output.

The original plan was to do both inside Phase 1. The first attempt at
the goldens revealed that the auto-resolution stages produce wrong
answers on the reference fixtures: hyottoko's labels OCR against a ~4px
strip and produce garbage, the gophers ship without the non-uniform
alpha that SPRITE-001 assumed, and a single above-threshold OCR noise
hit flips an unlabeled sheet to labeled. Locking that output as goldens
would freeze broken behavior; forcing explicit flags to dodge the
broken auto paths would defeat what the goldens are meant to assert.
SPRITE-002/003/004 capture the underlying defects; this proposal
captures the validation work that depends on them.

## Design Decisions (Settled)

### Reuse the goldens scaffolding from the first attempt

`tests/conftest.py` already ships an `--update-golden` pytest flag and a
session-scoped `update_golden` fixture; `tests/golden_helpers.py` holds
the `CliRunner` invocation, manifest normalization, per-PNG sha256
digest computation, and the `assert_pixel_locked_golden` helper.
SPRITE-005 reuses these as-is rather than reimplementing.

### `source.sha256` normalization

Goldens replace `manifest["source"]["sha256"]` with the literal string
`"<sha256>"`; the real hash is asserted separately as 64-char lowercase
hex matching the fixture bytes. Decided during the first attempt;
re-listed here so a future implementer doesn't relitigate.

### Per-fixture test files

Goldens split into one test file per fixture rather than one
parametrized file: `tests/test_hyottoko_golden.py`,
`tests/test_gopher_*_golden.py`, `tests/test_gopher_*_smoke.py` (exact
naming depends on SPRITE-003's fixture decision). Helpers stay in
`tests/golden_helpers.py`.

## Design Decisions (Open)

### Which fixture exercises the alpha-pass branch end-to-end?

Depends on SPRITE-003. If SPRITE-003 lands "re-source the gophers with
real transparency", the alpha-pass golden runs against `gopher-01.png`
under default flags, matching SPRITE-001's original testing strategy.
If SPRITE-003 lands "add a synthetic alpha-bearing fixture under
`tests/fixtures/`", the alpha-pass golden runs against the synthetic
fixture and the gopher tests cover only the color branch. SPRITE-005
adopts whichever shape SPRITE-003 settles on.

### Should the smoke test cover all three reference fixtures or only the

non-pixel-locked one?

SPRITE-001 specified per-PNG digest goldens for two fixtures and a
schema-only smoke test for the third. With one pixel-locked golden per
code-path branch, the third fixture (`gopher-02.png`, second alpha-pass
sheet) is the obvious smoke-test candidate. Confirm during
implementation that this still makes sense after SPRITE-003 changes the
fixture set.

### How aggressive should the empirical review be in filing follow-ups?

SPRITE-001's Milestone 7 specifies one follow-up proposal per visible
regression on the deferred-decision cells (HOT/MIND BLOWN/COLD halos,
DEAD skull bleed). Open question: should the review also check
non-deferred cells for unexpected artifacts (e.g., feathering on cells
SPRITE-001 didn't anticipate problems with), or stay narrowly scoped to
the two deferrals?

## Milestones

To be defined once the dependency proposals settle and the open
questions above are resolved. Likely shape, mirroring the extracted
Phase 1 milestones:

1. Golden-file tests: pixel-locked goldens for the labeled+color branch
   and the unlabeled+alpha branch (one fixture each), plus a smoke test
   for the third reference fixture. Generate goldens via the existing
   `--update-golden` mechanism; commit them under
   `tests/goldens/<fixture-name>/`.
2. Empirical review: run the full pipeline against all reference
   fixtures, inspect the deferred-decision cells (halos and bleed),
   file follow-up proposals for any visible regression, record verdicts
   in this proposal under a new "Empirical Review Notes" section.

## Decision Log

- 2026-05-06: Proposal created in `draft` status. Carries the work
  originally scoped as SPRITE-001 milestones 6 and 7; extracted because
  Milestone 1.6's first attempt surfaced defects (SPRITE-002, SPRITE-003,
  SPRITE-004) that this work depends on. Phase 1 closed as COMPLETE
  with milestones 1.1–1.5; SPRITE-001 marked `implemented`.

## References

- SPRITE-001 — original spec; its milestones 6 and 7 sections describe
  the work this proposal carries. Body of SPRITE-001 is intact as
  historical record.
- SPRITE-002, SPRITE-003, SPRITE-004 — the dependency proposals.
- `spec/phases/phase-1-sprite-unsheet-cli.md` — the closed phase whose
  "Extracted work" section references this proposal.
- `tests/conftest.py`, `tests/golden_helpers.py` — reusable test
  scaffolding from the first attempt.
- `~/projects/coding_agent_standards/practices/testing.md` — testing
  standards (golden files, table-driven cases).
