"""Typer entrypoint for sprite-unsheet."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import numpy as np
import typer
from PIL import Image

from sprite_unsheet import geometry, manifest, masking, ocr

app = typer.Typer(no_args_is_help=True, add_completion=False)


class LabelsMode(StrEnum):
    auto = "auto"
    on = "on"
    off = "off"


class KeyingMode(StrEnum):
    auto = "auto"
    color = "color"
    alpha = "alpha"


_DEFAULT_LABEL_FRACTION = 0.22


@app.command()
def main(
    sheet: Annotated[
        Path,
        typer.Argument(
            exists=True,
            dir_okay=False,
            readable=True,
            help="Path to the input sprite sheet (PNG).",
        ),
    ],
    rows: Annotated[
        int,
        typer.Option("--rows", min=1, help="Number of rows in the sprite grid."),
    ],
    cols: Annotated[
        int,
        typer.Option("--cols", min=1, help="Number of columns in the sprite grid."),
    ],
    out: Annotated[
        Path,
        typer.Option(
            "--out",
            file_okay=False,
            help="Output directory; created if missing. Same-named files are overwritten.",
        ),
    ],
    labels: Annotated[
        LabelsMode,
        typer.Option(
            "--labels",
            case_sensitive=False,
            help=(
                "Label handling. auto: detect via OCR confidence; on: force label "
                "processing; off: treat the whole cell as the glyph."
            ),
        ),
    ] = LabelsMode.auto,
    keying: Annotated[
        KeyingMode,
        typer.Option(
            "--keying",
            case_sensitive=False,
            help=(
                "Background-removal mode. auto: pass alpha through if input is RGBA "
                "with non-uniform alpha, else corner flood-fill; color: force "
                "flood-fill; alpha: require RGBA pass-through."
            ),
        ),
    ] = KeyingMode.auto,
    label_fraction: Annotated[
        float | None,
        typer.Option(
            "--label-fraction",
            min=0.0,
            max=1.0,
            help=(
                "Bottom-band height ratio used to split label from glyph. Hard "
                "override; bypasses per-sheet detection. Under --labels=auto, only "
                "changes the fraction used for OCR probing; the labeled-vs-unlabeled "
                "decision still runs from OCR confidence."
            ),
        ),
    ] = None,
    bg_tolerance: Annotated[
        int,
        typer.Option(
            "--bg-tolerance",
            min=0,
            help=(
                "Lab-distance tolerance for the corner flood-fill. Honored only when "
                "the resolved keying is color."
            ),
        ),
    ] = 8,
    margin: Annotated[
        tuple[int, int, int, int] | None,
        typer.Option(
            "--margin",
            help=(
                "Sheet margin (TOP RIGHT BOTTOM LEFT) in pixels. All four "
                "integers are required. When absent, the margin is detected "
                "from the corner pixel."
            ),
        ),
    ] = None,
    ocr_min_confidence: Annotated[
        int,
        typer.Option(
            "--ocr-min-confidence",
            min=0,
            max=100,
            help=(
                "Tesseract confidence floor; below this, the cell falls back to a "
                "coord-only filename. Under --labels=auto, also gates label-mode "
                "detection."
            ),
        ),
    ] = 60,
    dump_cells: Annotated[
        Path | None,
        typer.Option(
            "--dump-cells",
            file_okay=False,
            help="Write each raw cell crop to DIR/cell_r{r}c{c}.png.",
        ),
    ] = None,
    dump_masks: Annotated[
        Path | None,
        typer.Option(
            "--dump-masks",
            file_okay=False,
            help="Write the binary foreground mask per cell to DIR/mask_r{r}c{c}.png.",
        ),
    ] = None,
    dump_labels: Annotated[
        Path | None,
        typer.Option(
            "--dump-labels",
            file_okay=False,
            help="Write the label-band crop fed to OCR to DIR/label_r{r}c{c}.png.",
        ),
    ] = None,
) -> None:
    """Slice a sprite sheet into one transparent PNG per cell.

    Auto-detects whether the sheet is labeled (via OCR confidence) and whether
    to use color-keying or alpha pass-through. Always emits manifest.json next
    to the output PNGs.
    """
    sheet_image = Image.open(sheet)
    source_bytes = sheet.read_bytes()

    resolved_keying = masking.resolve_keying_mode(sheet_image, keying.value)

    if margin is None:
        resolved_margin = geometry.detect_margins(sheet_image)
        margin_source: manifest.MarginSource = "detected"
    else:
        resolved_margin = margin
        margin_source = "explicit"

    cells = list(geometry.slice_cells(sheet_image, rows, cols, margin=resolved_margin))

    fraction_needed = labels != LabelsMode.off or dump_labels is not None
    if label_fraction is not None:
        resolved_fraction: float | None = label_fraction
    elif fraction_needed:
        resolved_fraction = _DEFAULT_LABEL_FRACTION
    else:
        resolved_fraction = None

    if labels == LabelsMode.off:
        resolved_labels: ocr.ResolvedLabelsMode = "off"
        ocr_cache: dict[tuple[int, int], tuple[str, int]] | None = None
    else:
        cells_with_band = [
            (cell.row, cell.col, geometry.split_label_band(cell.cell_image, resolved_fraction)[1])
            for cell in cells
        ]
        resolved_labels, ocr_cache = ocr.resolve_labels_mode(
            cells_with_band, labels.value, ocr_min_confidence
        )

    out.mkdir(parents=True, exist_ok=True)
    if dump_cells is not None:
        dump_cells.mkdir(parents=True, exist_ok=True)
    if dump_masks is not None:
        dump_masks.mkdir(parents=True, exist_ok=True)
    if dump_labels is not None:
        dump_labels.mkdir(parents=True, exist_ok=True)

    cell_records: list[dict] = []
    for cell in cells:
        if dump_cells is not None:
            cell.cell_image.save(dump_cells / f"cell_r{cell.row}c{cell.col}.png")

        if resolved_labels == "on" or dump_labels is not None:
            glyph_band, label_band = geometry.split_label_band(cell.cell_image, resolved_fraction)
        else:
            glyph_band = cell.cell_image
            label_band = None

        if dump_labels is not None and label_band is not None:
            label_band.save(dump_labels / f"label_r{cell.row}c{cell.col}.png")

        slug: str | None = None
        confidence_int: int | None = None
        if resolved_labels == "on":
            if ocr_cache is not None:
                raw_text, confidence_int = ocr_cache[(cell.row, cell.col)]
            else:
                assert label_band is not None
                raw_text, confidence_int = ocr.run_ocr(label_band)
            sanitized = ocr.sanitize_label(raw_text)
            if confidence_int >= ocr_min_confidence and sanitized is not None:
                slug = sanitized
            else:
                slug = None
                confidence_int = None

        if resolved_keying == "color":
            rgb = np.array(glyph_band.convert("RGB"))
            mask = masking.flood_fill_mask(rgb, bg_tolerance)
            if dump_masks is not None:
                Image.fromarray(mask, mode="L").save(
                    dump_masks / f"mask_r{cell.row}c{cell.col}.png"
                )
            mask_for_composite = masking.feather_alpha(mask, sigma=1.0)
        else:
            mask = masking.alpha_passthrough(glyph_band)
            if dump_masks is not None:
                Image.fromarray(mask, mode="L").save(
                    dump_masks / f"mask_r{cell.row}c{cell.col}.png"
                )
            rgb = np.array(glyph_band.convert("RGB"))
            mask_for_composite = mask

        composite = masking.composite_rgba(rgb, mask_for_composite)
        filename = manifest.derive_filename(cell.row, cell.col, resolved_labels, slug)
        composite.save(out / filename)

        if slug is not None:
            cell_records.append(
                manifest.build_cell_record(
                    file=filename,
                    row=cell.row,
                    col=cell.col,
                    source_bbox=cell.bbox,
                    label=slug,
                    label_confidence=confidence_int,
                )
            )
        else:
            cell_records.append(
                manifest.build_cell_record(
                    file=filename,
                    row=cell.row,
                    col=cell.col,
                    source_bbox=cell.bbox,
                )
            )

    sheet_manifest = manifest.build_manifest(
        source_path=sheet,
        source_bytes=source_bytes,
        rows=rows,
        cols=cols,
        margin=resolved_margin,
        margin_source=margin_source,
        resolved_labels=resolved_labels,
        resolved_keying=resolved_keying,
        label_fraction=resolved_fraction if resolved_labels == "on" else None,
        cells=cell_records,
    )
    manifest.write_manifest(sheet_manifest, out)


if __name__ == "__main__":
    app()
