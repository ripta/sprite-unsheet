# Phase 6: Empirical review

**Goal**: Inspect the deferred-decision cells against the locked goldens, scan non-deferred cells for surprises, and
file follow-up proposals for any defect-level findings. **Status**: PLANNED **Complexity**: LOW **Dependencies**: Phase
5

## Scope

Implements: SPRITE-005 milestone 2 (empirical review). Closes SPRITE-005.

## Problem Statement

The goldens lock pipeline output as the regression contract; the empirical review is the last quality check before that
contract takes effect. Two SPRITE-001 deferrals are explicitly revisited here: halo on color-keyed cells (HOT/MIND
BLOWN/COLD) and foreground-on-foreground bleed under 8-connectivity flood-fill (DEAD skull). The hybrid review scope
from SPRITE-005's settled decisions applies: the deferred cells are the formal exit; the reviewer also informally scans
non-deferred cells and records surprising artifacts in a new "Empirical Review Notes" section in SPRITE-005.

## Design Decisions

All design decisions settled in SPRITE-005 (hybrid scope: narrow exit on deferred cells, broad informal scan, escalate
defect-level findings to follow-up proposals). This phase carries them out.

## Milestones

| Milestone | Description | Status |
|-----------|-------------|--------|
| 6.1 | Inspect deferred-decision cells; record findings | NOT STARTED |
| 6.2 | File follow-up proposals for defect-level findings | NOT STARTED |

### Milestone 6.1: Inspect deferred-decision cells; record findings

Tasks:

- Run the pipeline against all four fixtures (`hyottoko.png`, `gopher-01.png`, `gopher-02.png`, the synthetic alpha
  fixture) and visually inspect the cells flagged in SPRITE-001 for deferred decisions: HOT, MIND BLOWN, COLD halos on
  color-keyed cells; the DEAD skull for 8-connectivity flood-fill bleed.
- Informally scan the remaining cells across all fixtures.
- Add an "Empirical Review Notes" section to `spec/proposals/SPRITE-005-pipeline-validation.md` recording: which
  deferred cells were inspected, what was observed, and any surprising non-deferred artifacts that don't rise to defect
  level.

### Milestone 6.2: File follow-up proposals for defect-level findings

Tasks:

- For each defect-level finding from Milestone 6.1, file a follow-up proposal under `spec/proposals/` with the next
  available `SPRITE-NNN` number, matching the standard proposal format. Cross-reference the proposal from SPRITE-005's
  "Empirical Review Notes" section.
- If no defect-level findings exist, note that explicitly in the Empirical Review Notes ("no escalations") so the audit
  trail is unambiguous.
- Mark SPRITE-005's milestone 2 done in its Milestones section; advance SPRITE-005 status to `implemented`.

## Tracking Artifacts

- `spec/phases/index.md` — phase row goes `PLANNED` → `IN PROGRESS` at Milestone 6.1 start; flips to `COMPLETE` after
  Milestone 6.2.
- `spec/phases/phase-6-empirical-review.md` (this file).
- `spec/proposals/SPRITE-005-pipeline-validation.md` — adds an "Empirical Review Notes" section; status flips to
  `implemented` at phase close; decision log gets entries.
- `spec/proposals/index.md` — SPRITE-005 status column matches the proposal document.

## Acceptance Criteria

- [ ] Each SPRITE-001 deferred-decision cell has been inspected and a finding recorded.
- [ ] SPRITE-005 has an "Empirical Review Notes" section with deferred-cell findings and any non-deferred surprises.
- [ ] Each defect-level finding has a corresponding follow-up proposal filed; if none, the audit trail says so
  explicitly.
- [ ] SPRITE-005 status is `implemented` and the proposal index reflects it.
