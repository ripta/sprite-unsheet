# SPRITE-007: Tighten `--bg-tolerance` default after empirical sweep shows Tier 1 alone insufficient

**Status:** implemented
**Created:** 2026-05-09
**Updated:** 2026-05-09

## Dependencies

- SPRITE-006 (originating defect class; settled a two-tier mitigation but
  shipped Tier 1 only on a closeout claim that this proposal refutes).
- SPRITE-001 §"Foreground-on-foreground risk" (the original deferral that
  named the candidate mitigations, including the tighter `--bg-tolerance`
  default that this proposal resurrects as Tier 2).

## Summary

Lower the default `--bg-tolerance` in `src/sprite_unsheet/cli.py` from `24`
to `8`. The value was first settled at `12` based on the initial sweep; the
Phase 8 Milestone 8.3 full-sheet eyeball pass surfaced destructive bleed at
`tol=12` on gopher-01 cells the original sweep table did not enumerate
(`r1c2`, `r2c3`, `r2c4`), forcing the value down to `8`. See the Decision
Log entry dated 2026-05-09. Re-lock the `examples/gopher-01.png` goldens against the new
default. Defer the `examples/hyottoko.png` golden re-lock to SPRITE-008
because the hyottoko sheet has a separately-discovered slicing defect that
would otherwise launder broken bytes into the regression contract; during
that window, downgrade the hyottoko pixel-lock test to a smoke check.
SPRITE-006 settled a staged mitigation: Tier 1 = 4-connectivity, Tier 2 =
also tighten the tolerance default. Phase 7 closed after Tier 1 alone
with the note "Tier 1 sufficed; Tier 2 not applied." An empirical sweep
across all three reference fixtures shows that closeout claim was wrong:
Tier 1 fixed three of the four hyottoko cells SPRITE-006 named but left
destructive bleed in place on cells that the Phase 7 visual review did
not cover, including HOT (`r4c0`) — the headline SPRITE-006 case that the
closeout described as only "improved materially" with "some bleed through
the near-white flame core remains."

## Motivation

The Phase 5 goldens are the regression contract; running the CLI with
defaults today produces broken output on cells across all three reference
fixtures, and the goldens encode the broken bytes. Reproduction:

```sh
uv run sprite-unsheet examples/gopher-01.png --rows 5 --cols 7 --out /tmp/g
```

`/tmp/g/r0c0.png`, `r0c1.png`, `r0c2.png`, and several others render as
fragmented outlines with the pastel-blue gopher body removed by the
flood-fill. The bytes are sha256-identical to
`tests/goldens/gopher-01/digests.json`. The same sheet's `r0c5.png`,
`r0c6.png`, and `r3c3.png` render correctly because their bodies sit
behind a darker barrier (eye, hat brim, thicker outline) that breaks the
within-tolerance Lab chain before the corner-seeded fill reaches the body.

The defect class is identical to SPRITE-006's: `cv2.floodFill` runs in
floating-range mode, comparing each new pixel to its neighbor rather than
to the seed, so an antialiased edge ramp around the foreground forms a
continuous Lab-space path that the fill creeps across at
`--bg-tolerance=24`. SPRITE-006 settled both Tier 1 (4-connectivity, which
attacks diagonal bridges) and Tier 2 (a tighter default, which attacks the
within-tolerance reach). Only Tier 1 shipped.

## Empirical sweep

`scripts/bleed_sweep.py` runs the CLI at `--bg-tolerance ∈ {4, 8, 12, 16,
20, 24, 32}` against each fixture and composites a per-fixture contact
sheet plus per-cell strips under `tmp/bleed-sweep/` with one row per cell
and one column per tolerance value. Findings recorded inline so this
proposal stays useful after `tmp/` is wiped:

| Fixture | Cell | Cliff (foreground destroyed at) | Sweet spot |
|---------|------|----------------------------------|------------|
| gopher-01 | r0c0 | tol=24 | tol ≤ 20 |
| gopher-01 | r0c1 | tol=16 | tol ≤ 12 |
| gopher-01 | r0c2 | tol=20 | tol ≤ 16 |
| gopher-01 | r0c5, r0c6, r3c3 | tol=32 | tol ≤ 24 |
| gopher-02 | r0c3 (drool) | tol=24 | tol ≤ 20 |
| gopher-02 | r1c2 (target eyes), r1c3 (glasses) | tol=16 | tol ≤ 12 |
| gopher-02 | r4c3 (ice cube) | tol=24 | tol ≤ 20 |
| gopher-02 | r4c5 (crying) | tol=20 | tol ≤ 16 |
| gopher-02 | r2c3, r4c0, r4c6 | tol=32 | tol ≤ 24 |
| hyottoko | r4c0 (HOT) | tol=24 | tol ≤ 20 |
| hyottoko | r0c3 (GRINNING), r0c5 (LAUGHING), r5c6 | none observed | tol ≤ 32 |
| hyottoko | r5c2 (STAR-EYES) | tol=32 | tol ≤ 24 |

The most fragile cells observed across all three fixtures are gopher-01
`r0c1`, gopher-02 `r1c2`, and gopher-02 `r1c3`, all of which lose their
body at `tol=16`. `tol=12` keeps them intact and sits inside the sweet
spot for every other cell inspected. The named SPRITE-001/006 under-fill
risk — residual dotted-texture background near outer cells — is mild at
`tol=12`: there are slightly more residual checker pixels than at `tol=24`
on cells where 24 happens to work, but nothing approaching the destructive
bleed the current default produces elsewhere.

HOT (`r4c0`) is fully intact at `tol ≤ 20`: full red body, full silver
head ring, full flame core. The Phase 7 closeout description ("improved
materially" but "some bleed through the near-white flame core remains")
applies only to the post-Tier-1 default of `24`. Tier 2 alone resolves
HOT cleanly; Phase 7's "Tier 1 sufficed" claim was wrong.

## Process gap

Phase 7's empirical-review step inspected the four hyottoko cells named in
SPRITE-006 plus a small set of counter-examples and perimeter spot-checks.
It did not inspect the full corpus before re-locking the goldens. The
broken cells on gopher-01 (`r0c0`, `r0c1`, `r0c2`, and others), the broken
cell on gopher-02 (`r4c3` ice cube and `r0c3` drool), and HOT's residual
bleed all entered the regression contract silently. SPRITE-005's
"Empirical Review Notes" similarly enumerated only cells that drew the
reviewer's eye; nothing in the SPRITE-005 or Phase 7 process required a
full-sheet visual scan on every golden regen.

## Design Decisions (Settled)

### New default value

**Decision:** Lower `--bg-tolerance` default from `24` to `8`. Originally
settled at `12` based on the proposal-time sweep; revised to `8` after the
Phase 8 Milestone 8.3 full-sheet eyeball pass surfaced destructive bleed
at `tol=12` on gopher-01 cells absent from the sweep table.

**Rationale:** The original `12` decision rested on the sweep table's claim
that the most-fragile cells were gopher-01 `r0c1`, gopher-02 `r1c2`, and
gopher-02 `r1c3`, all with sweet spot `tol≤12`. The Milestone 8.3 eyeball
pass found that gopher-01 `r1c2`, `r2c3`, and `r2c4` exhibit destructive
bleed at `tol=12` — body removed entirely, only the outline surviving.
These cells were not surveyed in the original sweep table; their actual
sweet spot is `tol≤8`. The earlier rationale's claim that "a still-tighter
default would not fix any cell that 12 already fixes" was wrong because
the sweep table was incomplete. `8` is the highest value in the swept
range that keeps every gopher-01 cell observed in the eyeball pass intact;
the SPRITE-007 process change (full-sheet scan before re-locking goldens)
is the mechanism that produced the corrected evidence. The under-fill
fringe is moderately worse on outer cells than at `12`, but no destructive
bleed remains on the gopher-01 cells inspected. Gopher-01 `r2c6` retains
a known under-fill of its lower body at `tol=8` (sweet spot `tol≤4`); that
limitation is accepted rather than driving the default to `4`, which
would worsen the perimeter fringe on every outer cell across all three
fixtures.

### Help-text update

**Decision:** Update the `--bg-tolerance` help text in
`src/sprite_unsheet/cli.py` if the wording references the prior default
value `24`. Do not introduce new flag surface; the existing flag remains
the per-run override.

**Rationale:** Settled in SPRITE-006 Milestone 7.2 as a follow-on task if
the default changed. SPRITE-006 deferred the work because Tier 2 did not
ship; this proposal carries it through.

### Scope of golden re-lock under SPRITE-007

**Decision:** Re-lock `gopher-01` goldens only. Defer `hyottoko` golden
re-lock to SPRITE-008. `gopher-02` is unaffected because its test
(`tests/test_gopher_02_smoke.py`) is smoke-only and does not pixel-lock
output.

**Rationale:** `hyottoko` has a margin offset of 13px (top) and 19px
(left) from the sheet edge; the current `geometry.slice_cells` ignores
the margin and clips row 0 cells. Re-locking hyottoko at the new
default with the existing miscentered slicing would lock still-broken
bytes into the regression contract, which is the exact mistake this
proposal exists to correct. SPRITE-008 covers the slicing fix and
re-introduces the hyottoko pixel-lock with margin-corrected output.

### Hyottoko test during the SPRITE-007 → SPRITE-008 window

**Decision:** Downgrade `tests/test_hyottoko_golden.py` to a smoke check
during the window. Drop the `assert_pixel_locked_golden` call and the
real-sha256 manifest assertions; keep file count, manifest schema, and
labels/keying-mode assertions. Add a docstring note that the pixel-lock
is re-introduced under SPRITE-008.

**Rationale:** Tightening the default changes hyottoko bytes globally.
The choice is between (a) downgrading to smoke for one cycle, (b)
re-locking miscentered output, or (c) collapsing SPRITE-007 into
SPRITE-008. Option (a) is the only path that ships the bleed fix
immediately without laundering broken bytes. The downgrade is
transitional and reversed in SPRITE-008's milestones.

### Process change for empirical review

**Decision:** The golden re-lock milestone in any proposal that touches
masking or slicing must include a full-sheet visual scan against the
prior golden, not only cells named in the originating defect. The
reviewer documents the scan in the phase document by listing what was
checked and what changed; null findings ("no surprising changes") are
recorded explicitly. The visual artifacts produced by
`scripts/bleed_sweep.py` (and `scripts/inspect_margins.py` for slicing
work) are the canonical inputs to the scan. A user-eyeball pass against
those artifacts is required before the goldens are re-locked.

**Rationale:** The Phase 7 closeout was not lazy; the named cells were
inspected and improved. The gap was that the *unnamed* cells were never
checked, and a flood-fill default change is intrinsically a
whole-sheet-scope change. Embedding the full-sheet scan in the regen
checklist is the smallest change that prevents the same silent re-lock
on the next defect of this class.

**How to apply:** Add the requirement to this proposal's milestones
(see Milestones below) and to SPRITE-008's milestones. After both
proposals land, fold the same wording into any standing testing
guidance documents discovered to need it; that follow-up is out of
scope for this proposal.

## Design Decisions (Open)

None.

## Milestones

To be scheduled into a new phase. Four milestones, intended to be
mirrored 1:1 into the phase document:

1. Lower the `--bg-tolerance` default from `24` to `8` in
   `src/sprite_unsheet/cli.py`. Update help text if it references the
   prior default. Update or annotate any `tests/test_masking.py`
   assertions that hard-code `bg_tolerance=24` only if the default change
   breaks them; do not change the test parameter values themselves unless
   they are testing the default specifically. Originally executed at
   value `12`; revised down to `8` under Milestone 8.3's eyeball pass
   (complete 2026-05-09).
2. Downgrade `tests/test_hyottoko_golden.py` to a smoke check per the
   "Hyottoko test during the SPRITE-007 → SPRITE-008 window" decision.
   Add a docstring note pointing at SPRITE-008 as the proposal that
   restores the pixel-lock (complete 2026-05-09).
3. Run the sweep (`uv run python scripts/bleed_sweep.py`) and produce
   the per-cell strips under `tmp/bleed-sweep/`. Hand the strips to the
   user for an eyeball pass against the gopher-01 outputs at the new
   default; record the user's confirmation (or any cells the user wants
   re-checked) in the phase document. Then regenerate gopher-01
   goldens via
   `uv run pytest --update-golden tests/test_gopher_01_golden.py`,
   re-run `make test` and `make lint` without `--update-golden`. Do not
   regenerate hyottoko goldens; that is SPRITE-008's job
   (complete 2026-05-09).
4. Mark SPRITE-007 as `implemented`. Append a Decision Log entry to
   SPRITE-006 recording that Tier 2 shipped under SPRITE-007 with final
   value `8`. Append a Decision Log entry to SPRITE-001 §"Foreground-on-
   foreground risk" updating the prior closure note. Update
   `spec/proposals/index.md` and `spec/phases/index.md`
   (complete 2026-05-09).

## Decision Log

- 2026-05-09: Proposal created in `draft` status. Filed after empirical
  sweep showed Phase 7's "Tier 1 sufficed" claim contradicted by cells on
  all three reference fixtures, including HOT (`r4c0`) — the headline
  SPRITE-006 case. Default value settled at `12` from sweep data; Phase 7
  closeout's process gap captured as a settled decision rather than
  deferred.
- 2026-05-09: Hyottoko slicing defect surfaced during the sweep review:
  the sheet has a 13px top and 19px left margin that
  `geometry.slice_cells` ignores, clipping row 0 cells. Scope of this
  proposal narrowed to `gopher-01` golden re-lock; `hyottoko` re-lock
  deferred to SPRITE-008 with hyottoko's pixel-lock test transitionally
  downgraded to smoke. `gopher-02` falls inside the same slicing defect
  (4px top margin, much smaller) but its test is smoke-only, so no
  transitional change is required for it.
- 2026-05-09: Status advanced from `draft` to `accepted`. No open design
  questions remained; all five decisions settled at proposal-creation
  time held up under design review.
- 2026-05-09: Scheduled into Phase 8
  (`spec/phases/phase-8-tighten-bg-tolerance-default.md`). Status
  advanced from `accepted` to `scheduled`. The phase mirrors the four
  milestones above 1:1 and depends on Phase 7 (SPRITE-006). Hyottoko
  pixel-lock restoration remains owned by SPRITE-008 / Phase 9.
- 2026-05-09: Default value amended from `12` to `8` after Phase 8
  Milestone 8.3 full-sheet eyeball pass. The original sweep table
  (above) named gopher-01 `r0c1` as the most-fragile gopher-01 cell at
  `tol≤12`, but the eyeball pass found three cells the table did not
  enumerate — gopher-01 `r1c2`, `r2c3`, and `r2c4` — exhibiting
  destructive bleed at `tol=12`, intact only at `tol≤8`. The "New
  default value" Settled decision is updated in place; the original
  rationale's claim that a tighter default "would not fix any cell that
  12 already fixes" is documented as wrong because the sweep table was
  incomplete. This is exactly the failure mode the SPRITE-007 process
  change was filed to catch, and the process change worked: the
  full-sheet eyeball pass surfaced the gap before any goldens were
  re-locked. Gopher-01 `r2c6` retains a known under-fill of its lower
  body at `tol=8` (sweet spot `tol≤4`); accepted as a tradeoff against
  worsening perimeter fringe across all outer cells if the default
  dropped to `4`.
- 2026-05-09: Phase 8 closed COMPLETE. Final mitigation: `--bg-tolerance`
  default lowered from `24` to `8` in `src/sprite_unsheet/cli.py`;
  `tests/goldens/gopher-01/` regenerated against the new default;
  `tests/test_hyottoko_golden.py` transitionally downgraded to smoke
  pending SPRITE-008's margin-aware slicing fix and pixel-lock
  restoration. Status advanced from `scheduled` to `implemented`.
- 2026-05-09: Hyottoko pixel-lock restored under SPRITE-008 / Phase 9.
  The transitional smoke-only downgrade applied in Phase 8 Milestone
  8.2 has been reversed; `tests/test_hyottoko_golden.py` carries the
  pixel-lock and real-sha256 manifest assertions again, against
  margin-corrected output. SPRITE-007 status unchanged.

## References

- SPRITE-006 §"Mitigation" — the staged plan whose Tier 2 this proposal
  ships.
- SPRITE-006 Decision Log entry dated 2026-05-09 — the "Tier 1 sufficed"
  closure note that this proposal refutes.
- SPRITE-001 §"Foreground-on-foreground risk" — the original deferral.
- SPRITE-005 §"Empirical Review Notes" — the prior empirical-review
  output; the process gap captured here applies retroactively to the
  same scan style.
- SPRITE-008 — the follow-on proposal for margin-aware slicing that
  re-introduces the hyottoko pixel-lock.
- `src/sprite_unsheet/masking.py:43-73` — the flood-fill implementation
  (no changes proposed; the algorithmic change shipped under SPRITE-006).
- `src/sprite_unsheet/cli.py:95-105` — the `--bg-tolerance` flag and
  default value to be tightened.
- `scripts/bleed_sweep.py` — the sweep harness; `tmp/bleed-sweep/` holds
  the generated contact sheets and per-cell strips when the script has
  been run.
- `scripts/inspect_margins.py` — the margin-detection diagnostic used to
  scope the slicing defect; output under `tmp/inspect-margins/`.
- `tests/goldens/gopher-01/` — the locked goldens to be regenerated under
  this proposal.
- `tests/goldens/hyottoko/` — the locked goldens deferred to SPRITE-008.
- `tests/test_hyottoko_golden.py` — the test to be transitionally
  downgraded to smoke.
