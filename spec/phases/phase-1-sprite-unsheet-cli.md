# Phase 1: sprite-unsheet CLI

**Goal**: Ship the `sprite-unsheet` CLI end-to-end against the three reference sheets.
**Status**: PLANNED
**Complexity**: HIGH
**Dependencies**: None

## Scope

Implements: SPRITE-001 in full.

This phase carries SPRITE-001 from an empty repo to a working CLI plus
golden-file coverage and an empirical review of the deferred decisions. It is
intentionally one phase rather than several: the work decomposes cleanly into
the seven milestones inherited from the proposal, and each milestone is small
enough that splitting across phases would add tracking overhead without
isolating any meaningful risk.

## Problem Statement

The user has illustration sets distributed as flat sprite sheets, sometimes
labeled (`hyottoko.png`) and sometimes alpha-keyed and unlabeled
(`gopher-01.png`, `gopher-02.png`). Downstream use needs each glyph as an
individual transparent PNG with a meaningful filename, plus a manifest. Doing
this by hand is tedious and error-prone. SPRITE-001 specifies a single CLI
that handles both styles via mode auto-detection; this phase implements it.

## Design Decisions

All design decisions are settled in SPRITE-001. This phase does not make new
ones; if implementation surfaces an unsettled question, stop and revisit the
proposal rather than deciding inline.

Two deferrals from SPRITE-001 are revisited in Milestone 1.7:

- Halo / anti-aliasing on `keying=color` cells. Cells under inspection: HOT
  flame, MIND BLOWN cloud, COLD snowflake on `hyottoko.png`.
- Foreground-on-foreground bleed under 8-connectivity flood-fill with
  `--bg-tolerance=24`. Cell under inspection: DEAD skull on `hyottoko.png`.

For each visible regression, the milestone files a follow-up proposal naming
the chosen mitigation; nothing is silently absorbed into this phase.

## Milestones

| Milestone | Description | Status |
|-----------|-------------|--------|
| 1.1 | Project scaffolding | NOT STARTED |
| 1.2 | Geometry and slicing | NOT STARTED |
| 1.3 | Alpha masking and keying | NOT STARTED |
| 1.4 | OCR and label handling | NOT STARTED |
| 1.5 | Manifest and end-to-end orchestration | NOT STARTED |
| 1.6 | Golden-file tests | NOT STARTED |
| 1.7 | Empirical review and follow-ups | NOT STARTED |

### Milestone 1.1: Project scaffolding

Set up the Python package, build/lint/test toolchain, and CLI entrypoint
skeleton. No pipeline logic yet.

Tasks:

- `uv python pin 3.13` to create `.python-version`.
- `uv init` (or hand-author) `pyproject.toml` with project metadata and
  `[project.scripts] sprite-unsheet = "sprite_unsheet.cli:app"`.
- `uv add typer pillow numpy opencv-python pytesseract`.
- `uv add --dev pytest ruff`.
- Configure `[tool.ruff]` per `languages/python.md`
  (`target-version = "py313"`, `line-length = 100`, lint selectors
  `["E", "F", "W", "I", "UP", "B", "SIM", "RUF"]`).
- Create `src/sprite_unsheet/__init__.py`, `src/sprite_unsheet/py.typed`, and
  empty module files: `cli.py`, `geometry.py`, `masking.py`, `ocr.py`,
  `manifest.py`, `errors.py`.
- Define `SpriteUnsheetError` base and initial subclasses in `errors.py`
  (`SliceError`, `MaskError`, `OCRError`, `ManifestError`); add others as
  later milestones need them.
- Stub `cli.py` with a `typer.Typer(no_args_is_help=True)` app and the full
  entrypoint signature (sheet path, `--rows`, `--cols`, `--out`, the mode
  flags, the debug flags). Implementation can raise `NotImplementedError`
  for now.
- Replace `Makefile` with `fmt`, `lint`, `test`, `build` targets routed
  through `uv run`. Keep the existing `bin/rumdl fmt` invocation under
  `make fmt-md` (or fold it into `make fmt`) so markdown formatting is not
  lost.
- Add `tests/conftest.py` and an empty `tests/test_smoke.py`.
- Update README with the Tesseract install note (`brew install tesseract`).
- Verify: `uv run sprite-unsheet --help` exits zero and prints the full flag
  list; `make lint test` passes on the empty package.
- Mark phase status `IN PROGRESS` in `spec/phases/index.md` at the start of
  this milestone; mark this milestone `DONE` when finished.

### Milestone 1.2: Geometry and slicing

Implement cell slicing and per-sheet label-fraction detection. CLI gains its
first dump flag.

Tasks:

- Implement `geometry.slice_cells(image, rows, cols)` using floor-style
  integer math (`x0 = c*W // cols`, etc.). Return an iterable of
  `(row, col, bbox, cell_image)` records; `bbox` is a `(x0, y0, x1, y1)`
  tuple in PIL crop convention.
- Implement `geometry.split_label_band(cell_image, fraction)` returning
  `(glyph_band, label_band)`.
- Implement `geometry.detect_label_fraction(sheet, rows, cols)` using
  horizontal-intensity projection over the bottom region of the sheet.
  Return `(fraction, confidence)`; caller decides whether to use it or fall
  back to `0.22`.
- Wire `--dump-cells DIR` so each raw cell crop is written as
  `DIR/cell_r{r}c{c}.png`.
- Unit tests for `slice_cells`: divisible grid (e.g., 4×4 over 16×16 px),
  non-divisible grid (the 7×5 and 10×6 reference grids over typical sheet
  sizes), and the assertion that all source pixels are covered exactly
  once.
- Unit tests for `split_label_band`: basic split, fraction at 0.0 and 1.0,
  fraction values that produce 1px bands.
- Unit tests for `detect_label_fraction`: synthetic image with a clear gap
  (assert detected fraction is in expected range), synthetic image with no
  gap (assert low confidence so caller falls back).
- Run `make fmt lint test`.
- Mark milestone `DONE` in `spec/phases/index.md` and the milestone table
  above.

### Milestone 1.3: Alpha masking and keying

Implement the keying pipeline branches and per-sheet keying-mode resolution.

Tasks:

- Implement `masking.flood_fill_mask(image, bg_tolerance)` using
  `cv2.floodFill` with 8-connectivity from each of the four corners,
  inverted to a foreground mask.
- Implement `masking.feather_alpha(mask, sigma=1.0)` using a 1px Gaussian
  blur on the alpha edge.
- Implement `masking.alpha_passthrough(rgba_image)` returning the input
  alpha channel unchanged.
- Implement `masking.resolve_keying_mode(image, requested)`:
  - `auto` → inspect alpha; non-uniform alpha → `alpha`, else `color`.
  - `color` and `alpha` → return as-is, but `alpha` raises `MaskError` when
    the input lacks a non-uniform alpha channel.
- Implement `masking.composite_rgba(glyph_rgb, mask)` returning an RGBA
  image. Apply the 1px feather only when keying is `color`; for `alpha`
  pass the input alpha through untouched.
- Wire `--keying {auto,color,alpha}` and `--bg-tolerance INT` (default 24)
  in `cli.py`.
- Wire `--dump-masks DIR` so each binary foreground mask is written as
  `DIR/mask_r{r}c{c}.png`.
- Unit tests for `flood_fill_mask`: synthetic image with solid black
  background and a white square; assert the square survives and the
  background is masked out.
- Unit tests for `resolve_keying_mode`:
  - opaque RGB → `color`,
  - RGBA with all alpha=255 → `color`,
  - RGBA with mixed alpha → `alpha`,
  - explicit `alpha` on opaque input raises `MaskError`.
- Unit test for `alpha_passthrough`: round-trip an RGBA image and assert
  alpha bytes are byte-equal.
- Run `make fmt lint test`.
- Mark milestone `DONE` in tracking artifacts.

### Milestone 1.4: OCR and label handling

Implement OCR and the labels-mode resolution layer that drives both
auto-detection and per-cell label handling.

Tasks:

- Implement `ocr.run_ocr(label_band)` calling `pytesseract.image_to_data`
  with `--psm 7`; return `(raw_text, confidence)` where `confidence` is the
  numeric Tesseract confidence for the line.
- Implement `ocr.sanitize_label(raw_text)` lowercasing then matching
  `[a-z0-9]+`, joining matches. Empty result → `None`.
- Implement `ocr.resolve_labels_mode(cells_with_label_band, requested,
  min_confidence)`:
  - `auto` → OCR every cell's label band once; if any cell crosses
    `min_confidence`, return (`on`, cached_results); else (`off`, None).
  - `on` → return (`on`, None); per-cell OCR runs in the main loop.
  - `off` → return (`off`, None).
- Wire `--labels {auto,on,off}`, `--ocr-min-confidence INT` (default 60),
  and `--label-fraction FLOAT` in `cli.py`. Document the override semantics
  inline in the flag's help text per the proposal.
- Wire `--dump-labels DIR` so each label-band crop fed to OCR is written as
  `DIR/label_r{r}c{c}.png`.
- Unit tests for `sanitize_label`:
  - empty input → `None`,
  - punctuation-only → `None`,
  - mixed case alphanumeric → lowercase concatenation,
  - whitespace-separated words → concatenated tokens.
- Unit tests for `resolve_labels_mode`:
  - synthetic cells all below threshold → `off`,
  - synthetic cells with one above threshold → `on` with cached results,
  - explicit `on` and `off` short-circuit correctly.
- Tests skip cleanly when the system `tesseract` binary is missing
  (`pytest.importorskip` or a conftest fixture that probes
  `pytesseract.get_tesseract_version`).
- Run `make fmt lint test`.
- Mark milestone `DONE` in tracking artifacts.

### Milestone 1.5: Manifest and end-to-end orchestration

Wire all stages together in `cli.py`, add the manifest writer, and produce
real output against the reference sheets.

Tasks:

- Implement `manifest.build_cell_record(...)` returning a dict matching the
  schema in SPRITE-001 (omit `label`/`label_confidence` when not
  applicable).
- Implement `manifest.build_manifest(source_path, source_bytes, rows, cols,
  resolved_labels, resolved_keying, label_fraction, cells)` returning the
  full manifest dict. `source.path` is `Path(source_path).name`;
  `source.sha256` is computed from the raw input bytes; `label_fraction`
  is omitted when `resolved_labels == "off"`.
- Implement `manifest.write_manifest(manifest, out_dir)` writing
  `manifest.json` with stable key order and 2-space indent.
- Implement filename derivation in `manifest.derive_filename(row, col,
  resolved_labels, slug)`:
  - labeled + slug → `{slug}_r{row}c{col}.png`,
  - labeled + no slug → `cell_r{row}c{col}.png`,
  - unlabeled → `r{row}c{col}.png`.
- Orchestrate the full pipeline in `cli.py`:
  1. Load sheet via Pillow.
  2. Resolve keying mode (per-sheet).
  3. Resolve label fraction (per-sheet): explicit override → use it; else
     run detection and fall back to `0.22` on weak signal.
  4. Slice cells once.
  5. Resolve labels mode (per-sheet) using the cached label-band crops; if
     `auto` and the result is `on`, reuse the OCR results in the per-cell
     loop.
  6. Per-cell loop: split label/glyph bands as needed, OCR (or reuse
     cached), build mask via the resolved keying branch, composite RGBA,
     derive filename, save PNG, accumulate manifest entry.
  7. Write `manifest.json`.
- Ensure `--out DIR` is created if missing; overwrite same-named files;
  leave unrelated files in place.
- Run end-to-end smoke (manual, not yet golden):
  - `uv run sprite-unsheet examples/hyottoko.png --rows 6 --cols 10 --out tmp/hyottoko/`
  - `uv run sprite-unsheet examples/gopher-01.png --rows 5 --cols 7 --out tmp/gopher-01/`
  - `uv run sprite-unsheet examples/gopher-02.png --rows 5 --cols 7 --out tmp/gopher-02/`
  - Inspect output PNGs and `manifest.json` visually before promoting to
    goldens.
- Run `make fmt lint test`.
- Mark milestone `DONE` in tracking artifacts.

### Milestone 1.6: Golden-file tests

Lock the pipeline output against the reference sheets per
`practices/testing.md`.

Tasks:

- Add an `update-golden` mechanism: a pytest flag (e.g.,
  `--update-golden`) wired through `conftest.py`, or a
  `SPRITE_UNSHEET_UPDATE_GOLDEN=1` env var. Pick one and document it in
  the test file's module docstring.
- Lay out goldens under `tests/goldens/<fixture-name>/`:
  - `manifest.json` (with `source.sha256` normalized to a placeholder),
  - `filenames.txt` (sorted list of output PNG filenames),
  - per-cell PNG byte digests in a single `digests.json` keyed by filename.
- Pixel-locked test for `examples/hyottoko.png` (10 cols × 6 rows,
  resolves to `labels=on` + `keying=color`):
  - assert filenames match,
  - assert manifest matches (sha256 placeholder normalized),
  - assert per-PNG sha256 digests match.
- Pixel-locked test for `examples/gopher-01.png` (7 cols × 5 rows, resolves
  to `labels=off` + `keying=alpha`): same three assertions.
- Smoke test for `examples/gopher-02.png` (7 cols × 5 rows): assert cell
  count is 35 and manifest schema validates; no per-PNG digests.
- All three tests use `typer.testing.CliRunner` and run the CLI in a
  pytest `tmp_path` directory.
- Generate the goldens once via the update-golden mechanism; commit them.
- Run `make test`; confirm all pass on a clean checkout.
- Mark milestone `DONE` in tracking artifacts.

### Milestone 1.7: Empirical review and follow-ups

Revisit the deferred decisions from SPRITE-001 against real output. Decide
nothing inline; file follow-up proposals for any visible regression.

Tasks:

- Run the full pipeline against all three reference inputs and review the
  goldens.
- Halo inspection on `hyottoko.png`: open `hot_r*c*.png`,
  `mindblown_r*c*.png` (or whatever the sanitized slug resolves to for the
  cloud cell), and `cold_r*c*.png`. Look for visible halos around
  translucent / near-background foreground.
- Foreground-bleed inspection on `hyottoko.png`: open the DEAD skull cell.
  Look for chunks of the near-white glyph eaten away by the corner
  flood-fill via near-black anti-aliased pixels.
- For each visible regression, file a new proposal (`SPRITE-002`,
  `SPRITE-003`, ...) capturing:
  - the observed defect with cell coordinates and a screenshot reference,
  - the candidate mitigations from SPRITE-001's deferred-decision sections,
  - the chosen mitigation and rationale.
- Record the review outcome in this phase document under a new
  `## Empirical Review Notes` section: cell-by-cell verdict, plus any
  follow-up proposal IDs filed.
- Update SPRITE-001's status to `implemented` in
  `spec/proposals/SPRITE-001-sprite-unsheet-cli.md` and in
  `spec/proposals/index.md`.
- Update phase status to `COMPLETE` in this document and in
  `spec/phases/index.md`.
- Mark milestone `DONE`.

## Tracking Artifacts

This phase touches the following tracking artifacts; updates are part of the
work, not an afterthought.

- `spec/phases/index.md` — phase row goes from `PLANNED` → `IN PROGRESS` at
  Milestone 1.1 start, progress increments per milestone, status flips to
  `COMPLETE` at Milestone 1.7 end.
- `spec/phases/phase-1-sprite-unsheet-cli.md` (this file) — milestone
  statuses kept in sync with `index.md`.
- `spec/proposals/SPRITE-001-sprite-unsheet-cli.md` — status flips from
  `scheduled` to `implemented` at Milestone 1.7 end; decision log gets an
  entry with the date.
- `spec/proposals/index.md` — SPRITE-001 status column matches the proposal
  document.

## Acceptance Criteria

- [ ] `uv run sprite-unsheet --help` lists every flag from SPRITE-001 with
      sensible help text.
- [ ] `make fmt lint test` passes on a clean checkout.
- [ ] `examples/hyottoko.png` produces 60 PNGs plus `manifest.json` with
      labels populated where confidence permits and `cell_r{r}c{c}.png`
      fallbacks where it does not.
- [ ] `examples/gopher-01.png` and `examples/gopher-02.png` each produce 35
      PNGs plus `manifest.json` with coord-only filenames
      (`r{r}c{c}.png`).
- [ ] All three reference sheets have committed goldens; the pixel-locked
      pair (`hyottoko.png`, `gopher-01.png`) asserts manifest + per-PNG
      digests.
- [ ] Empirical review notes are recorded in this phase document; any
      visible regression has a filed follow-up proposal.
- [ ] SPRITE-001 status is `implemented` and the proposal index reflects
      it.
