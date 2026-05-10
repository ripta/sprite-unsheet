# SPRITE-001: Sprite sheet slicing CLI

**Status:** implemented
**Created:** 2026-05-05
**Updated:** 2026-05-09

## Dependencies

None.

## Summary

Build a Python CLI, `sprite-unsheet`, that takes a sprite sheet image plus a
`(rows, cols)` grid and writes one transparent-background PNG per cell into an
output directory, alongside a JSON manifest. When the sheet has labels under
each glyph the output filename is derived from the OCR'd label; otherwise it
falls back to coord-only naming. Reference inputs are `examples/hyottoko.png`
(6 × 10, opaque black background, white uppercase labels) and
`examples/gopher-01.png` / `examples/gopher-02.png` (transparent-background,
no labels).

## Motivation

The user has illustration sets distributed as flat sprite sheets, sometimes
with labels under each glyph (`hyottoko.png`) and sometimes without
(`gopher-01.png`, `gopher-02.png`). Downstream use (chat assets, UI, asset
pipelines) needs each glyph as an individual transparent PNG with a meaningful
filename. Doing this by hand for tens of cells per sheet is tedious and
error-prone; where labels exist they already encode the desired filename, and
where they don't, coord-derived names are good enough. The missing piece is
automation that slices, optionally OCR's, and alpha-masks consistently across
both styles. See `spec/research/problem.md` for the original problem statement
and `spec/research/idea.md` for prior design exploration.

## Design Decisions (Settled)

### Language and runtime

**Decision:** Python 3.13, managed exclusively with `uv`. Pin via `uv python
pin 3.13`.

**Rationale:** Required by the project's `python-project` profile (see
`~/projects/coding_agent_standards/languages/python.md`). `uv` removes manual
venv management and produces a committed lockfile.

### CLI framework

**Decision:** Typer.

**Rationale:** Standards profile (`python-cli.md`) prescribes Typer with
`no_args_is_help=True` and `[project.scripts]` entry points. Type-annotated
parameters give us free `--help` and validation.

### Image processing stack

**Decision:** Pillow for I/O, NumPy for mask arithmetic, OpenCV for flood-fill
and morphology, pytesseract as a shim over system Tesseract.

**Rationale:** This stack handles the four pipeline stages (slice, mask, OCR,
export) without leaving the Python ecosystem. OpenCV's `floodFill` with a
tolerance is precisely the operation needed to drop the textured black
background. `rembg` and other ML-based matters are deliberately excluded as
overkill for high-contrast foreground/background separation.

### System dependency

**Decision:** Tesseract is the only non-Python dependency, installed by the
user via `brew install tesseract`. Documented in `README.md`; not vendored.

**Rationale:** Tesseract is widely packaged, has stable releases, and avoids
redistributing binaries. The labels in scope are uppercase, single-word,
high-contrast — well within Tesseract's accuracy envelope.

### Project layout

**Decision:** `src/sprite_unsheet/` with the following modules:

- `cli.py` — Typer app, argument parsing, pipeline orchestration.
- `geometry.py` — sheet → cells slicing, label-band split.
- `masking.py` — corner-sample flood-fill + alpha feather.
- `ocr.py` — Tesseract invocation, label sanitization, confidence handling.
- `manifest.py` — manifest record assembly and JSON serialization.
- `errors.py` — package-level `SpriteUnsheetError` plus specific subclasses.

Tests mirror under `tests/`. `py.typed` marker ships in the package per PEP 561.

**Rationale:** Matches the standard `src/`-layout requirement and keeps each
pipeline stage independently testable.

### CLI shape

**Decision:** A single entrypoint that runs the full pipeline, with mode flags
that select label/keying behavior and debug flags to expose intermediate
artifacts. No subcommands.

```text
sprite-unsheet <sheet> --rows N --cols M --out DIR [flags]
```

`--out DIR` is created if it does not exist. If it exists, the run overwrites
files whose names this run would produce; files unrelated to the run are
left untouched. No `--force` flag; re-running while tuning flags is
expected to be friction-free.

Mode flags:

- `--labels {auto,on,off}` (default `auto`) — see "Label mode" below.
- `--keying {auto,color,alpha}` (default `auto`) — see "Keying mode" below.

Debug/tuning flags:

- `--dump-cells DIR` — write each raw cell crop to `DIR/cell_r{r}c{c}.png`.
- `--dump-masks DIR` — write the binary foreground mask per cell.
- `--dump-labels DIR` — write the label-band crop fed to OCR.
- `--label-fraction FLOAT` — bottom-band height ratio used to split label
  from glyph. Honored whenever labels are being processed, including
  `--labels=auto`'s probing phase. If set, hard-overrides per-sheet
  detection of the fraction value; if unset, the pipeline detects the band
  and falls back to `0.22` when detection confidence is low. Under
  `--labels=auto` the override only changes the fraction used for OCR
  probing; the labeled-vs-unlabeled call is still made from OCR confidence.
- `--bg-tolerance INT` (default `24`) — Lab-distance tolerance for the corner
  flood-fill. Honored only when the resolved keying is `color`, whether
  resolved from `--keying=color` or from `--keying=auto`.
- `--ocr-min-confidence INT` (default `60`) — Tesseract confidence floor; below
  this, the cell falls back to a coord-only filename. Under `--labels=auto`,
  this also gates label-mode detection.

**Rationale:** The user asked for one entrypoint for the final pipeline plus
enough hooks to debug each stage. Separate subcommands (`split`, `mask`, `ocr`)
would let each stage run alone but multiply CLI surface area for a tool that
almost always runs end-to-end. Debug flags hit the same goal at a fraction of
the cost. If a real need emerges to drive a stage standalone, subcommands can
be added in a follow-up proposal without breaking the existing entrypoint.

### Label mode

**Decision:** A three-state `--labels` flag with values `auto` (default),
`on`, `off`.

- In `auto`, run projective label-band detection on the sheet to pick a
  fraction (falling back to `0.22` when the projection signal is weak), OCR
  the bottom `fraction` of every cell, and look at the distribution of
  confidences. If no cell crosses `--ocr-min-confidence`, treat the sheet as
  label-less and emit coord-only filenames; otherwise use the OCR output per
  cell. Detection runs once per sheet whether or not the auto-decision
  ultimately resolves to labeled.
- `on` forces label-band processing. Cells below threshold still fall back to
  coord-only filenames, but the sheet is treated as labeled and per-cell
  label fields appear in the manifest where confidence permits.
- `off` skips the label band entirely. The whole cell is the glyph and every
  filename is coord-only.

**Rationale:** `hyottoko.png` has labels and `gopher-{01,02}.png` don't, so a
single fixed assumption breaks one of the two cases. Confidence-based
auto-detection reuses pipeline output and adds no extra work. The explicit
on/off override exists because OCR-confidence detection is heuristic; scripted
runs benefit from pinning behavior.

### Label-band split

**Decision:** Whenever labels are being processed — `--labels=on`, or
`--labels=auto` while it probes the sheet — detect the label band per sheet
by computing a horizontal-intensity projection over the bottom region of the
sheet, equivalently averaged across the bottom strip of every cell, and
locating the dominant gap that separates glyph rows from label rows. Apply
the derived fraction uniformly to every cell. If detection confidence is low,
fall back to the default `0.22`. `--label-fraction`, when set explicitly on
the command line, is a hard override and bypasses detection entirely.

**Rationale:** Per-sheet detection (rather than per-cell) averages out
intra-glyph horizontal noise; mouths, eyes, and other internal glyph features
that could mimic a label gap inside a single cell wash out when projecting
across the whole sheet. Falling back to the fixed fraction keeps behavior
deterministic when the projection signal is too weak. Treating an explicit
`--label-fraction` as a hard override gives users a one-flag escape hatch for
unusual sheets and keeps the flag's semantics simple: "trust me, use this
value."

### Halo / anti-aliasing fallback

**Decision:** Ship the baseline pipeline (corner flood-fill plus a 1px
Gaussian feather) without further mitigations. The empirical-review milestone
(see Milestones) inspects cells with translucent or near-background
foreground — HOT flame, MIND BLOWN cloud, COLD snowflake on `hyottoko.png`.
If visible halos remain, file a follow-up proposal that picks among the
candidate mitigations: morphological erode of the mask plus wider feather,
per-cell `--bg-tolerance` overrides via a sidecar config, or, last resort,
an `rembg`-backed matting mode behind a flag.

**Rationale:** No empirical signal yet; baseline may already be sufficient.
Picking a mitigation pre-emptively risks tuning against an imagined failure.
Locking the "no ML matting" decision and the simple feather as the starting
position keeps the dependency footprint small and leaves a clear escape hatch
in a follow-up proposal if needed. This applies only to `keying=color` mode;
`keying=alpha` inputs already ship with clean edges.

### Foreground-on-foreground risk

**Decision:** Ship the baseline pipeline as designed: corner flood-fill from
all four corners with `--bg-tolerance` default `24` and 8-connectivity. The
empirical-review milestone validates the DEAD cell on `hyottoko.png` (and
other near-white cells) for foreground bleed via near-black anti-aliased
pixels. If bleed is observed, file a follow-up proposal with the chosen
mitigation: 4-connectivity neighborhood, a tighter `--bg-tolerance` default,
or per-cell tolerance overrides via a sidecar config.

**Rationale:** This is fundamentally empirical — whether the combination of
tolerance, connectivity, and the anti-aliased edges of a near-white glyph
produces a clean cut or a bleed cannot be answered without running the
pipeline. Pre-emptively switching to 4-connectivity or a tighter tolerance
would risk under-fill on the textured background visible near the sheet's
outer cells. Defer to empirical review; capture the answer in a follow-up if
bleed is observed.

### Scope: single-sheet invocation

**Decision:** The CLI accepts exactly one sheet per invocation. Batch
processing of a directory of sheets is out of scope. If the user later wants
to process many sheets at once, the existing entrypoint can be wrapped (a
shell loop, `xargs`) without code changes; if first-class batch support
becomes desirable, file a follow-up proposal that covers parallelism, shared
manifests, and per-sheet flag overrides.

**Rationale:** Batch mode adds nontrivial design surface — output directory
layout, manifest aggregation, error handling on partial failures, parallel
processing — without a concrete user need yet. Single-sheet keeps the CLI
small and composable; if and when batch is needed, it is a clean follow-up.

### Keying mode

**Decision:** A three-state `--keying` flag with values `auto` (default),
`color`, `alpha`.

- In `auto`, inspect the input. If it is RGBA with non-uniform alpha (some
  pixels translucent or transparent), pass the alpha channel through
  unchanged as the mask. Otherwise, run the corner-flood-fill pipeline
  described under "Pipeline".
- `color` forces flood-fill regardless of input mode.
- `alpha` requires an RGBA input with non-uniform alpha and passes it
  through; errors if the input is opaque.

**Rationale:** `gopher-{01,02}.png` ship with a clean alpha channel; running
flood-fill on transparent corners is wasted work and risks eating into
foreground when a cell happens to have an opaque corner. `hyottoko.png` is
opaque RGB and needs flood-fill. Auto-detection picks the right path from a
single property of the input. The override flags exist for inputs where
auto-detection is wrong, e.g., an RGBA file that should still be color-keyed.

### Pipeline

**Decision:** Resolve effective label and keying modes once per sheet from
the flags and input inspection, then run the per-cell pipeline. Per-sheet
resolution, in order:

1. Resolve keying mode. Under `auto`, inspect the input's alpha channel and
   pick `alpha` for non-uniform alpha, `color` otherwise.
2. Resolve label fraction. If `--label-fraction` was passed, use it. Else if
   labels are on or being probed under `auto`, run projective band detection
   and use the detected fraction when the signal is strong, falling back to
   `0.22` when it is weak.
3. Resolve labels mode. Under `auto`, OCR the bottom `fraction` of every cell
   once. If any cell crosses `--ocr-min-confidence`, set the resolved labels
   mode to `on` and reuse the OCR results in the per-cell loop; otherwise set
   it to `off` and discard the OCR results.

Per cell, iterated row-major (`r=0..rows-1`, then `c=0..cols-1`):

1. Crop the cell from the sheet using floor-style integer boundaries:
   `x0 = c*W // cols`, `y0 = r*H // rows`, `x1 = (c+1)*W // cols`,
   `y1 = (r+1)*H // rows`. Cells differ by at most 1px in size when the grid
   does not divide evenly; all source pixels are accounted for. PIL boxes
   are right/bottom-exclusive.
2. If labels are on (or being probed under `auto`), split the bottom
   `label_fraction` as the label band; the top remainder is the glyph band.
   Otherwise, the whole cell is the glyph band.
3. If labels are on or being probed, OCR the label band with Tesseract
   `--psm 7` (single text line). Sanitize to `[a-z0-9]+` lowercase. A
   sanitized result that is empty — for instance, OCR returned only
   punctuation — is treated the same as a sub-threshold confidence: the cell
   falls back to `cell_r{row}c{col}.png` and the manifest omits `label` and
   `label_confidence` for that cell.
4. Build the alpha mask for the glyph band:
   - Under `keying=color`, sample the four corner pixels of the glyph band to
     determine background color, run OpenCV `floodFill` with 8-connectivity
     from each corner using `--bg-tolerance`, invert to get a foreground
     mask.
   - Under `keying=alpha`, take the input alpha channel of the glyph band as
     the mask directly.
5. If keying is `color`, apply a 1px Gaussian blur to the alpha edge to
   reduce jaggies. Under `keying=alpha` the input alpha is passed through
   untouched. Composite glyph RGB plus mask into RGBA.
6. Write the PNG to `out/`, append a manifest entry.

**Rationale:** Each stage is mechanical and testable in isolation.
Corner-sampled flood-fill (rather than a global "all black pixels become
transparent") tolerates the dotted texture seen near the sheet's outer cells
without bleeding into the foreground. A 1px feather is the cheapest fix for
the halo problem and avoids any heavyweight matting. Branching on label and
keying modes at the top of the per-cell loop keeps the rest of the pipeline
uniform.

### Output naming

**Decision:** Filename shape depends on whether the sheet is labeled, with
row and column always present:

- Labeled sheet, cell with confident OCR: `{slug}_r{row}c{col}.png` where
  `slug` is the sanitized OCR result.
- Labeled sheet, cell below `--ocr-min-confidence`: `cell_r{row}c{col}.png`.
  The literal `cell_` prefix flags per-cell OCR failures so they stand out
  next to their slugged neighbors.
- Unlabeled sheet, whether `--labels=off` or `auto` resolved to off:
  `r{row}c{col}.png`.

**Rationale:** Embedding coords guarantees uniqueness even when OCR collisions
exist; the reference sheet has two cells labeled `KISSING`. Keeping coords in
the filename also stabilizes output when an OCR result changes between runs.
Dropping the `cell_` prefix on sheet-level no-label cases avoids prefix noise
on every file when labels were never expected, while keeping it for per-cell
OCR failures preserves visual distinction at the file-manager level.

### Manifest schema

**Decision:** Always emit `manifest.json` next to the PNGs:

```json
{
  "source": {"path": "hyottoko.png", "sha256": "..."},
  "grid": {"rows": 6, "cols": 10},
  "labels": "on",
  "keying": "color",
  "label_fraction": 0.22,
  "cells": [
    {
      "file": "happy_r0c0.png",
      "row": 0,
      "col": 0,
      "source_bbox": [0, 0, 140, 128],
      "label": "happy",
      "label_confidence": 96
    }
  ]
}
```

Field conventions:

- `source.path` is the basename of the input sheet, not the path passed on
  the command line. The sha256 carries identity; the basename keeps goldens
  stable across machines.
- `labels` and `keying` are the resolved modes for the sheet, after `auto`
  has settled. `label_fraction` is the fraction actually used for the
  label-band split; it is omitted when `labels` is `off`.
- `cells` is ordered row-major.
- `source_bbox` is `[x0, y0, x1, y1]` in PIL crop convention, right/bottom
  exclusive. It describes the **full cell** in the source sheet, not the
  glyph band that ends up in the PNG. The glyph band is recoverable as
  `[x0, y0, x1, y0 + (y1 - y0) * (1 - label_fraction)]` when `labels` is on.
- `label` and `label_confidence` are present per cell only when `labels` is
  `on` and the cell crossed `--ocr-min-confidence` with a non-empty
  sanitized slug; otherwise they are omitted.

**Rationale:** A manifest gives downstream tooling a programmatic index without
re-parsing filenames, captures OCR confidence for triage, and records the
original bbox so the sheet can be reconstructed if needed. Storing the
resolved modes and the resolved `label_fraction` makes auto-mode runs
self-documenting and lets goldens assert on what the pipeline actually
decided. Full-cell bboxes keep grid alignment uniform regardless of label
state.

### Testing strategy

**Decision:** pytest via `uv run pytest`, using `typer.testing.CliRunner`.
Two tiers of fixtures, with one pixel-locked golden per code-path branch:

Pixel-locked goldens — exercised on three fixtures, one per branch:

- `examples/hyottoko.png` (10 cols × 6 rows) covers the labeled +
  `keying=color` path.
- `examples/gopher-01.png` (7 cols × 5 rows) covers the unlabeled +
  `keying=color` path. The original assumption that this fixture exercised
  the alpha branch was wrong; both gopher fixtures ship as RGBA with
  alpha=255 everywhere and resolve to `color` under auto. See SPRITE-003.
- A synthetic alpha-bearing fixture under `tests/fixtures/`, hand-built
  once with PIL and committed as static bytes, covers the unlabeled +
  `keying=alpha` path. See SPRITE-003 for the rationale on why the alpha
  branch is exercised by a synthetic fixture rather than a re-sourced
  gopher.

For each pixel-locked golden, tests assert:

- The expected list of label slugs (or coord-only filenames in the no-label
  case) is produced.
- `manifest.json` matches a stored golden (modulo the source sha).
- Per-cell PNG byte digests match goldens, with an `update-golden` mechanism
  to refresh after deliberate changes.

Smoke fixture — `examples/gopher-02.png` (7 cols × 5 rows) runs end-to-end
and asserts the expected cell count and manifest validity, without per-pixel
digest checks.

All three reference fixtures (`hyottoko.png`, `gopher-01.png`,
`gopher-02.png`) have non-divisible grid dimensions on at least one axis,
so the floor-style cell-boundary math in the pipeline is exercised by every
real-fixture run. The synthetic alpha fixture's grid is chosen freely and
is not required to be non-divisible; it exists to lock the alpha branch,
not to exercise boundary math.

**Rationale:** Matches `practices/testing.md` (golden file tests, table-driven
cases). One pixel-locked sheet per branch (labeled + color / unlabeled +
color / unlabeled + alpha) covers all three code paths without redundant
golden maintenance. The second gopher sheet as a smoke test catches
sheet-style regressions where the pipeline fails on slightly different
content, cheaply and without accumulating golden churn.

## Design Decisions (Open)

None. All open questions resolved as of 2026-05-05; deferred items are tied
to the empirical-review milestone or to follow-up proposals.

## Milestones

1. Project scaffolding — `pyproject.toml` with
   Typer/Pillow/numpy/opencv-python/pytesseract deps, `src/sprite_unsheet/`
   skeleton, `Makefile` (`fmt`, `lint`, `test`, `build`), `.python-version`, ruff
   config, `py.typed`.
2. Geometry + slicing — `geometry.py` with grid math and `--dump-cells` wiring.
3. Alpha masking — `masking.py` with corner flood-fill, feather, and
   `--dump-masks`.
4. OCR — `ocr.py` with Tesseract invocation, sanitization, confidence
   threshold, and `--dump-labels`.
5. Manifest + export — `manifest.py`, end-to-end orchestration in `cli.py`,
   filename sanitization.
6. Golden-file tests — fixtures, `examples/hyottoko.png` ground-truth labels,
   manifest golden, per-PNG digests; `examples/gopher-01.png` pixel-locked
   goldens for the alpha-pass / no-label branch; `examples/gopher-02.png`
   smoke test.
7. Empirical review and follow-ups — run the pipeline against all three
   reference inputs and inspect cells flagged by deferred decisions: HOT
   flame, MIND BLOWN cloud, COLD snowflake (halo risk), and DEAD skull
   (foreground bleed risk). For each visible regression, file a follow-up
   proposal with the chosen mitigation.

## Decision Log

- 2026-05-05: Proposal created in `draft` status.
- 2026-05-05: Decided on a single CLI entrypoint with debug flags rather than
  per-stage subcommands.
- 2026-05-05: Decided to always emit `manifest.json` (not gated behind a flag).
- 2026-05-05: Output PNGs contain the glyph only; the label band is OCR'd and
  discarded from the image.
- 2026-05-05: Added `gopher-01.png` and `gopher-02.png` as reference inputs
  for unlabeled, pre-transparent sheets; expanded scope from labeled-only.
- 2026-05-05: `--labels {auto,on,off}` flag with auto-detect via OCR
  confidence as default; explicit overrides for scripted use.
- 2026-05-05: `--keying {auto,color,alpha}` flag with auto-detect on alpha
  channel as default; explicit overrides for unusual inputs.
- 2026-05-05: Label-band split uses per-sheet projective detection with the
  derived fraction applied uniformly across cells; explicit
  `--label-fraction` is a hard override, otherwise fall back to `0.22` when
  detection confidence is low.
- 2026-05-05: Test fixtures use a two-tier strategy: pixel-locked goldens
  for `hyottoko.png` and `gopher-01.png` (one per code-path branch),
  smoke-only for `gopher-02.png`.
- 2026-05-05: Halo / anti-aliasing mitigation deferred to a follow-up
  proposal triggered by visible halos in golden outputs. Baseline ships
  corner flood-fill + 1px Gaussian feather only.
- 2026-05-05: Foreground-on-foreground bleed risk (DEAD skull) deferred to
  the empirical-review milestone; baseline keeps 8-connectivity flood-fill
  and `--bg-tolerance=24`.
- 2026-05-05: Added an explicit empirical-review milestone (#7) so deferred
  questions are tracked rather than lost.
- 2026-05-05: Batch / multi-sheet processing is out of scope for SPRITE-001;
  a follow-up proposal covers it if first-class support is needed.
- 2026-05-05: Status advanced to `accepted`; ready for scheduling into a
  phase.
- 2026-05-05: 1px Gaussian feather is guarded on `keying=color`; alpha-keyed
  inputs pass their alpha through untouched. Resolves a conflict between the
  pipeline step and the halo decision.
- 2026-05-05: Filename shape varies by sheet-level label state. Unlabeled
  sheets emit `r{row}c{col}.png`; labeled sheets emit `{slug}_r{row}c{col}.png`
  per cell, falling back to `cell_r{row}c{col}.png` when a cell's OCR is
  below threshold. Reconciles the Summary's "coord-only" wording with the
  Output naming decision.
- 2026-05-05: Under `--labels=auto`, projective band detection runs first
  (with `0.22` as the weak-signal fallback), OCR runs once over the detected
  band, and the labeled-vs-unlabeled call is made from OCR confidence. Pins
  the ordering left ambiguous between the Label mode and Label-band split
  decisions.
- 2026-05-05: `--out DIR` is created if missing and overwrites same-named
  files on re-run. No `--force` flag; tuning loops are expected to be
  friction-free.
- 2026-05-05: Cell boundaries are computed with floor-style integer math
  (`c*W // cols`, etc.) so non-divisible grids are accepted silently. All
  three reference fixtures have non-divisible dimensions on at least one
  axis, so this path is exercised by every golden run.
- 2026-05-05: Manifest `source.path` is the basename of the input sheet,
  not the verbatim CLI argument. The sha256 carries identity; the basename
  keeps goldens stable across machines.
- 2026-05-05: `source_bbox` is `[x0, y0, x1, y1]` in PIL crop convention
  (right/bottom exclusive) and describes the full cell, not the glyph band.
  The manifest also records the resolved `labels`, `keying`, and
  `label_fraction`, so the glyph band is recoverable without re-running.
- 2026-05-05: `--label-fraction` under `--labels=auto` overrides only the
  fraction value used for OCR probing; auto's labeled-vs-unlabeled decision
  still runs from OCR confidence.
- 2026-05-05: An OCR result that sanitizes to an empty slug, even at high
  confidence, is treated as below-threshold: the cell falls back to
  `cell_r{row}c{col}.png` and the manifest omits `label` /
  `label_confidence`.
- 2026-05-05: Pipeline step 4 explicitly uses 8-connectivity for
  `floodFill`. This was previously only stated in the foreground-bleed
  deferral; now it is part of the pipeline spec.
- 2026-05-05: Cells in the manifest are ordered row-major.
- 2026-05-05: `examples/gopher-01.png` and `examples/gopher-02.png` are
  both 7 cols × 5 rows; `examples/hyottoko.png` is 10 cols × 6 rows.
  Recorded in the testing strategy so fixture grids are not re-derived.
- 2026-05-05: Status advanced to `scheduled`; promoted to Phase 1
  (`spec/phases/phase-1-sprite-unsheet-cli.md`) as a single phase with
  seven milestones mirroring the proposal's milestone list.
- 2026-05-06: Milestone 1.6 (golden-file tests) attempt surfaced three
  empirical defects against the reference fixtures, captured as follow-up
  proposals SPRITE-002 (label-fraction detection misfires on hyottoko and
  the gophers), SPRITE-003 (gopher fixtures ship as RGBA-uniform-alpha,
  not non-uniform alpha as this proposal assumed), and SPRITE-004 (OCR
  auto-resolution flips on a single above-threshold noise hit).
- 2026-05-06: Milestones 6 (golden-file tests) and 7 (empirical review)
  extracted to a new proposal, SPRITE-005, which depends on SPRITE-002,
  SPRITE-003, and SPRITE-004 being implemented first. The body of this
  proposal is left intact as historical record; SPRITE-005 is the
  authoritative spec for the extracted work going forward.
- 2026-05-06: Status advanced to `implemented`. Phase 1 closed as
  COMPLETE with milestones 1.1–1.5 done; the extracted milestones live
  in SPRITE-005 and will be implemented in a future phase once their
  dependencies land.
- 2026-05-08: Testing-strategy section updated to reflect the fixture
  split settled by SPRITE-003. The original assignment of
  `gopher-01.png` to the `keying=alpha` pixel-locked golden is
  superseded: all three real fixtures ship as RGBA with alpha=255
  everywhere, so `gopher-01.png` covers unlabeled + color and the
  alpha branch is covered by a synthetic alpha-bearing PNG committed
  under `tests/fixtures/`. SPRITE-001 stays `implemented`; this is a
  doc edit only.
- 2026-05-09: §"Foreground-on-foreground risk" deferral closed via
  SPRITE-006. Mitigation shipped: Tier 1 only, the 4-connectivity
  flood-fill in `masking.flood_fill_mask`. Tier 2 (`--bg-tolerance`
  default tightening) and the deferred Options 3/4 (per-cell sidecar
  overrides, foreground-similarity guard) were not required. SPRITE-001
  stays `implemented`; the body is untouched as historical record.
- 2026-05-09: Tier 2 subsequently shipped under SPRITE-007 after an
  empirical sweep refuted the "Tier 1 sufficed" claim above. The
  `--bg-tolerance` default in `src/sprite_unsheet/cli.py` was lowered
  from `24` to `8` and the gopher-01 goldens re-locked. The named
  outer-cell under-fill risk from this section's Rationale ("textured
  background visible near the sheet's outer cells") was the watch-out
  for the change; it presented as a moderate increase in residual
  checker pixels at `tol=8` versus `tol=24`, accepted as a tradeoff
  against the destructive bleed the prior default produced. The
  deferred Options 3 and 4 (per-cell sidecar overrides,
  foreground-similarity guard) remain unused. SPRITE-001 stays
  `implemented`; the body is untouched as historical record.

## References

- `spec/research/problem.md` — original problem statement.
- `spec/research/idea.md` — prior design exploration of the CV pipeline.
- `~/projects/coding_agent_standards/profiles/python-cli.md` — required CLI
  conventions.
- `~/projects/coding_agent_standards/languages/python.md` — language standards.
- `~/projects/coding_agent_standards/practices/testing.md` — testing standards
  (golden files, table-driven cases).
