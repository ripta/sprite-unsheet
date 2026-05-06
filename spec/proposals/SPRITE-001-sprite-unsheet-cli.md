# SPRITE-001: Sprite sheet slicing CLI

**Status:** draft
**Created:** 2026-05-05
**Updated:** 2026-05-05

## Dependencies

None.

## Summary

Build a Python CLI, `sprite-unsheet`, that takes a sprite sheet image plus a
`(rows, cols)` grid and writes one transparent-background PNG per cell into an
output directory, alongside a JSON manifest. Each output is named from the
cell's label, OCR'd from a band beneath the emoji glyph. The reference input is
`examples/hyottoko.png` (6 rows × 10 columns, black background, white uppercase
labels).

## Motivation

The user has illustration sets distributed as flat sprite sheets. Downstream
use (chat assets, UI, asset pipelines) needs each glyph as an individual
transparent PNG with a meaningful filename. Doing this by hand for ~60 cells
per sheet is tedious and error-prone, and the labels embedded under each glyph
already encode the desired filename — so the only missing piece is automation
that slices, OCR's, and alpha-masks consistently. See
`spec/research/problem.md` for the original problem statement and
`spec/research/idea.md` for prior design exploration.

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

**Decision:** A single entrypoint that runs the full pipeline, with debug flags
to expose intermediate artifacts. No subcommands.

```text
sprite-unsheet <sheet> --rows N --cols M --out DIR [flags]
```

Debug/tuning flags:

- `--dump-cells DIR` — write each raw cell crop to `DIR/cell_r{r}c{c}.png`.
- `--dump-masks DIR` — write the binary foreground mask per cell.
- `--dump-labels DIR` — write the label-band crop fed to OCR.
- `--label-fraction FLOAT` (default `0.22`) — bottom-band height ratio used to
  split label from glyph.
- `--bg-tolerance INT` (default `24`) — Lab-distance tolerance for the corner
  flood-fill.
- `--ocr-min-confidence INT` (default `60`) — Tesseract confidence floor; below
  this, the cell falls back to a coord-only filename.

**Rationale:** The user asked for one entrypoint for the final pipeline plus
enough hooks to debug each stage. Separate subcommands (`split`, `mask`, `ocr`)
would let each stage run alone but multiply CLI surface area for a tool that
almost always runs end-to-end. Debug flags hit the same goal at a fraction of
the cost. If a real need emerges to drive a stage standalone, subcommands can
be added in a follow-up proposal without breaking the existing entrypoint.

### Pipeline

**Decision:** Per cell, in order:

1. Crop the cell from the sheet using uniform `(W/cols, H/rows)` math.
2. Split the bottom `label_fraction` as the label band; the top remainder is
   the glyph band.
3. OCR the label band with Tesseract `--psm 7` (single text line). Sanitize to
   `[a-z0-9]+` lowercase.
4. On the glyph band, sample the four corner pixels to determine background
   color, run OpenCV `floodFill` from each corner with `--bg-tolerance`, invert
   to get a foreground mask.
5. Apply a 1px Gaussian blur to the alpha edge to reduce jaggies, composite
   into RGBA.
6. Write the PNG to `out/`, append a manifest entry.

**Rationale:** Each stage is mechanical and testable in isolation.
Corner-sampled flood-fill (rather than a global "all black pixels become
transparent") tolerates the dotted texture seen near the sheet's outer cells
without bleeding into the foreground. A 1px feather is the cheapest fix for the
halo problem and avoids any heavyweight matting.

### Output naming

**Decision:** `{slug}_r{row}c{col}.png` where `slug` is the sanitized OCR
result, or `cell` if OCR confidence is below the threshold. Row/col are always
present.

**Rationale:** Embedding coords guarantees uniqueness even when OCR collisions
exist (the reference sheet has two cells labeled `KISSING`) and keeps the
output stable when an OCR result changes between runs.

### Manifest schema

**Decision:** Always emit `manifest.json` next to the PNGs:

```json
{
  "source": {"path": "sheet.png", "sha256": "..."},
  "grid": {"rows": 6, "cols": 10},
  "cells": [
    {
      "file": "happy_r0c0.png",
      "label": "happy",
      "label_confidence": 96,
      "row": 0,
      "col": 0,
      "source_bbox": [0, 0, 96, 105]
    }
  ]
}
```

**Rationale:** A manifest gives downstream tooling a programmatic index without
re-parsing filenames, captures OCR confidence for triage, and records the
original bbox so the sheet can be reconstructed if needed.

### Testing strategy

**Decision:** pytest via `uv run pytest`, using `typer.testing.CliRunner`.
`examples/hyottoko.png` is the golden fixture. Tests assert:

- The expected list of label slugs is produced.
- `manifest.json` matches a stored golden (modulo the source sha).
- Per-cell PNG byte digests match goldens, with an `update-golden` mechanism to
  refresh after deliberate changes.

**Rationale:** Matches `practices/testing.md` (golden file tests, table-driven
cases). Pixel-level digests catch regressions in the masking or feathering
steps that would otherwise go unnoticed.

## Design Decisions (Open)

### Label-band split

**Question:** Should the band split be a fixed fraction or detected per-sheet?

**Options:**

- (A) Fixed `label_fraction`, exposed via flag. Simple, deterministic.
- (B) Projective analysis on horizontal intensity within each cell to find the
  gap between glyph and label.

**Lean:** (A). Revisit only if a real sheet breaks it.

### Halo / anti-aliasing fallback

**Question:** What do we do if corner flood-fill leaves visible halos on translucent elements (HOT flame, MIND BLOWN
cloud, COLD snowflake)?

**Options:**

- (A) Morphological erode of the mask + alpha feather widening.
- (B) Optional `rembg` integration behind `--matte=ai`.
- (C) Per-cell tolerance override loaded from a sidecar config.

**Lean:** Defer until we see real failures on `examples/hyottoko.png`. Likely (A) suffices.

### Foreground-on-foreground risk

**Question:** The DEAD skull is near-white. Does corner flood-fill correctly stop at the skull edge, or does it bleed
via near-black anti-aliased pixels?

**Action:** Validate empirically on the DEAD cell during implementation. If bleed is observed, constrain the flood-fill
with a 4-connectivity neighborhood and tighter tolerance.

### Batch mode

**Question:** Should the CLI accept a directory of sheets in one invocation?

**Resolution:** Out of scope for SPRITE-001. Track as a future proposal.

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
   manifest golden, per-PNG digests.

## Decision Log

- 2026-05-05: Proposal created in `draft` status.
- 2026-05-05: Decided on a single CLI entrypoint with debug flags rather than
  per-stage subcommands.
- 2026-05-05: Decided to always emit `manifest.json` (not gated behind a flag).
- 2026-05-05: Output PNGs contain the glyph only; the label band is OCR'd and
  discarded from the image.

## References

- `spec/research/problem.md` — original problem statement.
- `spec/research/idea.md` — prior design exploration of the CV pipeline.
- `~/projects/coding_agent_standards/profiles/python-cli.md` — required CLI
  conventions.
- `~/projects/coding_agent_standards/languages/python.md` — language standards.
- `~/projects/coding_agent_standards/practices/testing.md` — testing standards
  (golden files, table-driven cases).
