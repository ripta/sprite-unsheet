# SPRITE-005: Pipeline validation — golden-file tests and empirical review

**Status:** scheduled
**Created:** 2026-05-06
**Updated:** 2026-05-08

## Dependencies

- SPRITE-002 (label-fraction detection misfires) — accepted
- SPRITE-003 (keying auto-detection misclassifies the gopher fixtures) —
  accepted
- SPRITE-004 (OCR auto-resolution flips on a single noise hit) —
  accepted

All three must be `implemented` before SPRITE-005 can move out of `draft`
into design or schedule. Their designs are settled, so SPRITE-005's open
questions can be resolved against those decisions in advance. The shape
of the goldens still depends on the dependency proposals' settled
decisions (e.g., SPRITE-003 chose "synthetic alpha-bearing fixture under
`tests/fixtures/`", which determines which fixture exercises the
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
parametrized file. Concrete file inventory (resolved 2026-05-07
alongside the alpha-fixture and smoke-scope decisions below):

- `tests/test_hyottoko_golden.py` — pixel-locked golden, labeled +
  color branch.
- `tests/test_gopher_01_golden.py` — pixel-locked golden, unlabeled +
  color branch.
- `tests/test_gopher_02_smoke.py` — schema-only smoke test, no per-cell
  pixel locking.
- `tests/test_synthetic_alpha_golden.py` — pixel-locked golden,
  unlabeled + alpha branch, runs against the SPRITE-003 synthetic
  fixture under `tests/fixtures/`.

Helpers stay in `tests/golden_helpers.py`.

### Alpha-pass branch fixture: synthetic, per SPRITE-003

**Decision:** the alpha-pass pixel-locked golden runs against the
SPRITE-003 synthetic fixture committed under `tests/fixtures/`, not
against any real gopher. The real gopher fixtures cover only the color
branch.

**Rationale:** SPRITE-003 settled on Option 3 (synthetic
alpha-bearing PNG, hand-built once with PIL, committed as static
bytes). SPRITE-005 adopts that shape directly: re-sourcing the gophers
was rejected upstream as a chicken-and-egg loop, and dropping the
alpha-pass golden would leave the alpha branch without end-to-end
regression coverage.

### Smoke-test scope: schema-only on `gopher-02.png`

**Decision:** the third reference fixture, `gopher-02.png`, gets a
schema-only smoke test rather than another pixel-locked golden or no
test at all. The smoke test asserts the pipeline runs to completion
and produces a structurally valid manifest with the expected file
count; it does not lock per-cell pixel digests.

**Rationale:** with the synthetic fixture covering the alpha branch
and `hyottoko.png` + `gopher-01.png` already pixel-locking the two
color-branch variants, `gopher-02.png` adds no new code-path coverage.
Pixel-locking it would double regeneration noise without catching a
new class of regression. Dropping it entirely would leave a shipped
reference fixture with no test coverage at all. A schema-only smoke
catches structural regressions cheaply while leaving pixel-level
diffs to the fixtures that exercise unique branches. This matches
SPRITE-001's original two-pixel-locked-plus-one-smoke split, just
re-indexed for the new fixture set.

### Empirical review scope: hybrid (narrow exit, broad informal scan)

**Decision:** the empirical review's formal exit criterion is the
narrow SPRITE-001 §"Milestone 7" scope — inspect the deferred-decision
cells (HOT/MIND BLOWN/COLD halos on color-keyed fixtures; DEAD skull
bleed under 8-connectivity flood-fill) and file a follow-up proposal
per visible regression. In addition, while the reviewer is already
inspecting fixture output, they scan non-deferred cells and record any
surprising artifact in a new "Empirical Review Notes" section in this
proposal. Surprises that rise to the level of actual defects get
escalated to follow-up proposals; minor artifacts stay as notes.

**Rationale:** the goldens are committed before the empirical review
runs, so the review is the last quality check before the locked
output becomes the regression contract. A strict narrow scope would
lock unreviewed pixels for every cell SPRITE-001 didn't pre-flag; a
broad sweep would expand the milestone into open-ended artifact
triage. The hybrid keeps the milestone's exit tightly bounded, makes
the empirical pass actually inspect what gets locked, and provides an
audit trail for future readers who want to know what the reviewer
saw and chose not to escalate.

## Design Decisions (Open)

None.

## Milestones

Open questions are resolved; concrete milestone shape:

1. Golden-file tests:
   - Pixel-locked golden for `examples/hyottoko.png` (labeled + color).
   - Pixel-locked golden for `examples/gopher-01.png` (unlabeled +
     color).
   - Pixel-locked golden for the SPRITE-003 synthetic fixture under
     `tests/fixtures/` (unlabeled + alpha).
   - Schema-only smoke test for `examples/gopher-02.png`.

   Generate goldens via the existing `--update-golden` mechanism;
   commit them under `tests/goldens/<fixture-name>/`.
2. Empirical review: run the full pipeline against all reference
   fixtures, inspect the deferred-decision cells (HOT/MIND BLOWN/COLD
   halos, DEAD skull bleed), file follow-up proposals for any visible
   regression on those cells. Informally scan non-deferred cells and
   record any surprising artifacts in a new "Empirical Review Notes"
   section in this proposal; escalate to a follow-up proposal only if
   the artifact rises to defect-level.

This milestone is responsible for revisiting SPRITE-001's two
deferred decisions: halo on color-keyed cells (HOT/MIND BLOWN/COLD)
and foreground-on-foreground bleed under 8-connectivity flood-fill
(DEAD skull). The "Empirical Review Notes" section is where those
revisits are recorded.

## Decision Log

- 2026-05-06: Proposal created in `draft` status. Carries the work
  originally scoped as SPRITE-001 milestones 6 and 7; extracted because
  Milestone 1.6's first attempt surfaced defects (SPRITE-002, SPRITE-003,
  SPRITE-004) that this work depends on. Phase 1 closed as COMPLETE
  with milestones 1.1–1.5; SPRITE-001 marked `implemented`.
- 2026-05-07: Corrected dependency status references from `implemented`
  to `accepted`; SPRITE-002, SPRITE-003, and SPRITE-004 are accepted but
  not yet implemented. Status advanced to `designing` to begin resolving
  the open questions against settled dependency decisions.
- 2026-05-07: Settled "alpha-pass branch fixture": adopt SPRITE-003's
  synthetic alpha-bearing fixture under `tests/fixtures/`; real gophers
  cover only the color branch.
- 2026-05-07: Settled "smoke-test scope": `gopher-02.png` gets a
  schema-only smoke test; `hyottoko.png` + `gopher-01.png` + the
  synthetic fixture are pixel-locked.
- 2026-05-07: Settled "empirical review scope": hybrid — narrow
  (deferred cells only) is the milestone's formal exit; the reviewer
  also informally scans non-deferred cells and records surprises in a
  new "Empirical Review Notes" section, escalating only defect-level
  findings to follow-up proposals.
- 2026-05-07: All open questions resolved. Status advanced from
  `designing` to `accepted` despite SPRITE-002/003/004 still being
  `accepted` rather than `implemented`; the proposal's self-imposed
  "deps must be implemented before leaving draft" gate was overridden
  on user direction. Scheduling into a phase still requires those deps
  to land first.
- 2026-05-07: Scheduled into Phase 5 (`spec/phases/phase-5-golden-file-tests.md`,
  golden-file tests) and Phase 6 (`spec/phases/phase-6-empirical-review.md`,
  empirical review). Status advanced to `scheduled`. The proposal's two
  milestones map one-to-one onto the two phases. Phases 5 and 6 still depend
  on Phases 2, 3, and 4 landing first.
- 2026-05-08: Phase 5 milestone 5.1 landed: pixel-locked golden for
  `examples/hyottoko.png` (labeled + color branch) committed under
  `tests/goldens/hyottoko/` via `tests/test_hyottoko_golden.py`. Phase 5
  status advanced to IN PROGRESS; SPRITE-005 stays `scheduled` until
  Phases 5 and 6 both close.
- 2026-05-08: Phase 5 milestone 5.2 landed: pixel-locked golden for
  `examples/gopher-01.png` (unlabeled + color branch) committed under
  `tests/goldens/gopher-01/` via `tests/test_gopher_01_golden.py`. Phase 5
  progress 1/4 → 2/4; SPRITE-005 stays `scheduled`.
- 2026-05-08: Phase 5 milestone 5.3 landed: pixel-locked golden for the
  synthetic alpha fixture `tests/fixtures/synth-alpha-2x2.png` (unlabeled +
  alpha branch) committed under `tests/goldens/synth-alpha-2x2/` via
  `tests/test_synthetic_alpha_golden.py`. `tests/golden_helpers.py` gained a
  `FIXTURES_ROOT` constant and `run_cli` gained an optional `fixture_root`
  parameter so the helper resolves fixtures from either `examples/` or
  `tests/fixtures/`. Phase 5 progress 2/4 → 3/4; SPRITE-005 stays `scheduled`.
- 2026-05-08: Phase 5 milestone 5.4 landed: schema-only smoke test for
  `examples/gopher-02.png` via `tests/test_gopher_02_smoke.py`. The test
  asserts 35 PNGs plus `manifest.json`, the manifest's top-level keys, the
  `source`/`grid` shapes, and that `cells` is a list of 35 entries with the
  expected per-cell keys; no per-cell pixel digests, matching the
  schema-only scope. Phase 5 progress 3/4 → 4/4; phase status flipped to
  COMPLETE. SPRITE-005 stays `scheduled` until Phase 6 also closes.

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
