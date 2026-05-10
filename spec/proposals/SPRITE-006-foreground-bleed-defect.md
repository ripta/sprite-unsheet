# SPRITE-006: Corner flood-fill bleeds into foreground on cells with bright non-red highlights

**Status:** implemented
**Created:** 2026-05-09
**Updated:** 2026-05-09

## Dependencies

- SPRITE-001 (originating pipeline; the "Foreground-on-foreground risk"
  deferral named the candidate mitigations carried forward here).
- SPRITE-005 (the empirical-review milestone that surfaced this defect
  class against the locked goldens).

## Summary

`masking.flood_fill_mask` runs an 8-connectivity flood-fill from each of the
four corners of a cell in CIE Lab space with default `--bg-tolerance=24` and
unions the results into a background mask. On `examples/hyottoko.png`, four
cells exhibit destructive foreground bleed where the flood-fill traverses a
bright non-red highlight (white teeth/tears, yellow stars, the HOT flame's
near-white core) and consumes large parts of the red character body along
the way: HOT (`r4c0`, `hot_r4c0.png`), GRINNING (`r0c3`, `cell_r0c3.png`),
LAUGHING (`r0c5`, `cell_r0c5.png`), and STAR-EYES (`r5c2`, `cell_r5c2.png`).
The four cells render as fragmented silhouettes in the locked goldens.

## Motivation

The Phase 5 goldens lock pipeline output as the regression contract; the
four affected cells are part of the locked corpus, which means the broken
output ships as the canonical product on every run. The HOT case was the
SPRITE-001 §"Foreground-on-foreground risk" deferral's hook — bleed
observed on a near-white-element cell — and resolves in the affirmative;
the three additional cells were surfaced during SPRITE-005's informal
non-deferred scan and share the same defect class. SPRITE-005's
"Empirical Review Notes" disposition for HOT reads in full:

> severe foreground bleed — most of the red character body has been removed
> by the flood-fill; only fragments of the head outline and the flame
> itself remain. The deferred halo concern does not apply; what is observed
> is bleed, not a residual fringe.

The DEAD-skull bleed concern (the other half of SPRITE-001's deferral) did
not reproduce; that deferral closed clean. The halo deferral on HOT/COLD/
MIND BLOWN closed with no cell-specific halo on COLD or MIND BLOWN; HOT's
problem turned out to be bleed rather than halo and is folded into this
proposal.

## Reproduction

```sh
uv run sprite-unsheet examples/hyottoko.png --rows 6 --cols 10 --out /tmp/h
```

Inspect the four cells listed above in `/tmp/h/`. The locked goldens are
the same bytes — `tests/goldens/hyottoko/digests.json` records the per-cell
sha256 of the broken output, and `tests/goldens/hyottoko/filenames.txt`
confirms the four filenames are part of the regression contract.

Counter-examples (cells with similarly bright highlights that render
intact, per the SPRITE-005 notes): HEART-EYES, COOL, MIND BLOWN, and
LAUGHING at `r5c6`. The trigger is therefore not "bright highlight present"
alone.

## Root cause analysis

`src/sprite_unsheet/masking.py:43-73`:

```python
lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
height, width = lab.shape[:2]
diff = (int(bg_tolerance),) * 3
flags = 8 | (255 << 8) | cv2.FLOODFILL_MASK_ONLY
seeds = ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1))

bg = np.zeros((height, width), dtype=np.uint8)
for seed in seeds:
    lab_copy = lab.copy()
    mask_buf = np.zeros((height + 2, width + 2), dtype=np.uint8)
    cv2.floodFill(lab_copy, mask_buf, seed, 0, diff, diff, flags)
    bg = np.maximum(bg, mask_buf[1:-1, 1:-1])
```

`src/sprite_unsheet/cli.py:95-105` defines the default `--bg-tolerance=24`;
that constant is the only knob currently controlling how aggressively the
fill spreads.

Three properties of this pipeline combine to produce the observed bleed:

1. **8-connectivity** allows the fill to step diagonally as well as
   axially, so a single anti-aliased pixel at a corner of a glyph stroke
   is enough to bridge two regions that 4-connectivity would keep apart.
2. **Lab tolerance of 24 from any corner** lets the fill cross
   anti-aliased edges between the dotted background, white/yellow
   highlights inside the character, and the surrounding red body. The
   per-step comparison is to the seed corner, not to the immediate
   neighbor, so once the fill has reached a bright-highlight pixel the
   chain extends until it runs out of within-tolerance neighbors.
3. **No foreground-similarity guard.** The mask is the union of four
   corner-seeded fills; nothing in the pipeline asks "is this pixel
   plausibly foreground" before classifying it as background.

The four affected cells share a single visual trait: a high-contrast
non-red region (white teeth or tears on GRINNING/LAUGHING, yellow stars
on STAR-EYES, the near-white flame core on HOT) that touches enough
pixels within tolerance of one of the corner seeds to provide an
unbroken Lab-space path from outside the character to inside it.
Counter-examples (HEART-EYES, COOL, MIND BLOWN, LAUGHING at `r5c6`)
have either smaller or visually-isolated bright regions whose
neighborhoods stay outside the corner-seed tolerance band.

## Design Decisions (Settled)

### Mitigation

**Question:** Which mitigation should ship?

**Candidate options carried forward from SPRITE-001 §"Foreground-on-
foreground risk":**

1. **Switch flood-fill connectivity from 8 to 4.** Narrows the
   neighborhood so diagonal anti-aliased pixels no longer bridge regions.
   SPRITE-001's stated risk: "would risk under-fill on the textured
   background visible near the sheet's outer cells." Needs verification
   against all locked goldens, not only the four affected cells.
2. **Tighten the default `--bg-tolerance`.** The current default is `24`
   (Lab units). A lower default reduces the within-tolerance reach at
   the cost of more residual background dots near character edges.
   Same outer-cell-textured-background risk as Option 1.
3. **Per-cell tolerance overrides via a sidecar config.** Keeps the
   default tuning intact; lets the user (or a future per-fixture config)
   force a tighter tolerance only on cells where bleed is observed.
   Highest specification cost; lowest risk of regressing other cells.

A foreground-similarity guard inside the flood-fill (a fourth option
not in SPRITE-001's deferral) would also fit the slot but adds a
heuristic that is harder to spec cleanly than any of the three above.

**Decision:** Staged plan. Ship Option 1 (4-connectivity flood-fill)
first as the smallest change that targets a named root cause. If 4-
connectivity alone fails the selection criteria below, the
implementation milestone falls back to combining Option 1 with Option 2
(4-connectivity plus a tightened `--bg-tolerance` default; initial
candidate values `16` and `12`). Options 3 and 4 are deferred as
escape hatches; if neither tier of the staged plan finds a viable point,
the implementation milestone stops and reopens those options as a
follow-up proposal rather than expanding scope mid-implementation.

**Rationale:** 4-connectivity is the cheapest credible attempt at the
algorithmic fix — a single flag change in `masking.flood_fill_mask`,
no new spec surface, targeting root cause #1 (diagonal anti-aliased
pixels bridging regions). Tightening `--bg-tolerance` stays in reserve
because the existing flag already gives users a per-run override;
lowering the default is a one-constant change targeting root cause #2
(Lab-tolerance reach). The sidecar option pushes spec cost onto every
new fixture that triggers the bug and treats the algorithm-level defect
as a per-fixture workaround. The similarity-guard option moves off
`cv2.floodFill` to a hand-rolled traversal with an ill-specified
heuristic. Both are disproportionate as a first move; both remain
available if the staged plan fails.

**Selection criteria for the implementation milestone.** Each tier runs
against `examples/hyottoko.png`, `examples/gopher-01.png`, and
`examples/gopher-02.png` before re-locking the goldens. The four
affected cells (HOT `r4c0`, GRINNING `r0c3`, LAUGHING `r0c5`,
STAR-EYES `r5c2`) must improve. The locked goldens for the rest of
each sheet must not regress visibly; the dotted-texture background
fringe near outer cells is the named under-fill risk to watch for.
The synthetic alpha fixture is unaffected because the alpha branch
does not run the flood-fill.

## Design Decisions (Open)

None.

## Milestones

Scheduled into [Phase 7](../phases/phase-7-foreground-bleed-mitigation.md).
Three milestones, mirrored 1:1 from the phase document:

1. Apply Tier 1 (4-connectivity); verify against fixtures; regenerate
   goldens (complete 2026-05-09).
2. Apply Tier 2 (tighten `--bg-tolerance` default; candidates `16` then
   `12`) only if Tier 1 acceptance is not met. If both tiers fail, stop
   the phase and file a follow-up proposal covering Options 3 and 4
   (complete 2026-05-09 — Tier 1 sufficed; Tier 2 not applied).
3. Update SPRITE-001 §"Foreground-on-foreground risk" deferral note with
   the chosen mitigation; advance SPRITE-006 to `implemented`
   (complete 2026-05-09).

## Decision Log

- 2026-05-09: Proposal created in `draft` status. Filed under Phase 6
  Milestone 6.2 (SPRITE-005's empirical-review escalation hook). Defect
  class covers four cells on `examples/hyottoko.png`: HOT (`r4c0`),
  GRINNING (`r0c3`), LAUGHING (`r0c5`), STAR-EYES (`r5c2`). Three candidate
  mitigations carried forward verbatim from SPRITE-001 §"Foreground-on-
  foreground risk"; selection deferred.
- 2026-05-09: Mitigation settled as a staged plan. Tier 1 ships Option 1
  (4-connectivity flood-fill); Tier 2 falls back to Option 1 + Option 2
  (also tighten `--bg-tolerance` default, initial candidates `16` and
  `12`). Options 3 and 4 deferred as escape hatches if both tiers fail.
  Status advanced from `draft` to `designing`.
- 2026-05-09: All open questions resolved. Status advanced to `accepted`;
  ready for scheduling into a phase. ADR not warranted: the change is
  local to `masking.flood_fill_mask` and reversible by flag flip plus
  golden regeneration.
- 2026-05-09: Status advanced to `scheduled`. Promoted to
  [Phase 7](../phases/phase-7-foreground-bleed-mitigation.md)
  (`spec/phases/phase-7-foreground-bleed-mitigation.md`) as a single phase
  with three milestones mirroring the proposal's milestone list. Single
  phase rather than splitting Tier 1 / Tier 2 across phases, because
  Tier 2 is conditional on Tier 1's empirical verification — a separate
  Tier 2 phase would risk being a phantom phase that never runs.
- 2026-05-09: Phase 7 started. Milestone 7.1 (Tier 1 — 4-connectivity
  flood-fill) underway against the three reference fixtures.
- 2026-05-09: Tier 1 verified. 4-connectivity flag flip in
  `masking.flood_fill_mask` resolved the bleed on three of the four
  named hyottoko cells (GRINNING `r0c3`, LAUGHING `r0c5`, STAR-EYES
  `r5c2`) outright; HOT (`r4c0`) improved materially — both flame
  embers and a fuller head outline are preserved versus the prior
  fragmented silhouette, though some bleed through the near-white
  flame core remains. Spot-checks on perimeter cells of all three
  fixtures and on the SPRITE-006 counter-examples (HEART-EYES, COOL,
  MIND BLOWN, LAUGHING `r5c6`) showed no visible regressions; the
  named dotted-texture under-fill risk did not surface. Both gopher
  fixtures saw broad improvements with no regressions. Milestone 7.2
  closed without applying Tier 2 — Tier 1 sufficed against the
  acceptance criteria. `tests/goldens/hyottoko/` and
  `tests/goldens/gopher-01/` regenerated; `make test` and `make lint`
  pass.
- 2026-05-09: Phase 7 closed COMPLETE. Final mitigation: Tier 1
  (4-connectivity) only; Tier 2 not applied. SPRITE-001
  §"Foreground-on-foreground risk" deferral closure recorded in that
  proposal's Decision Log. Status advanced from `scheduled` to
  `implemented`.
- 2026-05-09: Tier 2 subsequently shipped under SPRITE-007 after an
  empirical sweep refuted the "Tier 1 sufficed" claim above; cells
  across all three reference fixtures, including HOT (`r4c0`) — the
  headline SPRITE-006 case — still exhibited destructive bleed at the
  shipped `--bg-tolerance` default of `24`. SPRITE-007 lowered the
  default to `8` (originally settled at `12` based on a sweep table,
  revised down to `8` after the Phase 8 Milestone 8.3 full-sheet
  eyeball pass surfaced gopher-01 cells absent from the original
  sweep). SPRITE-006 status remains `implemented`; the body is left
  intact as historical record of the original Tier 1 decision.

## References

- SPRITE-001 §"Foreground-on-foreground risk" — the originating deferral;
  named the three candidate mitigations.
- SPRITE-001 §"Halo / anti-aliasing fallback" — the halo deferral that
  inspired the HOT inspection; resolved separately by SPRITE-005's notes
  (no cell-specific halo on COLD or MIND BLOWN).
- SPRITE-005 §"Empirical Review Notes" — defect findings, including the
  "Bleed pattern in cells with bright non-red highlights" subsection that
  enumerates the four affected cells and the counter-examples.
- `src/sprite_unsheet/masking.py:43-73` — the flood-fill implementation.
- `src/sprite_unsheet/cli.py:95-105` — the `--bg-tolerance` default.
- `tests/goldens/hyottoko/digests.json`,
  `tests/goldens/hyottoko/filenames.txt` — the locked goldens that
  currently encode the broken output.
