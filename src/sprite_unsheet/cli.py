"""Typer entrypoint for sprite-unsheet."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import numpy as np
import typer
from PIL import Image

from sprite_unsheet import geometry, masking

app = typer.Typer(no_args_is_help=True, add_completion=False)


class LabelsMode(StrEnum):
    auto = "auto"
    on = "on"
    off = "off"


class KeyingMode(StrEnum):
    auto = "auto"
    color = "color"
    alpha = "alpha"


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
    ] = 24,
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
    cells = list(geometry.slice_cells(sheet_image, rows, cols))

    if dump_cells is not None:
        dump_cells.mkdir(parents=True, exist_ok=True)
        for cell in cells:
            cell.cell_image.save(dump_cells / f"cell_r{cell.row}c{cell.col}.png")

    if dump_masks is not None:
        resolved_keying = masking.resolve_keying_mode(sheet_image, keying.value)
        dump_masks.mkdir(parents=True, exist_ok=True)
        for cell in cells:
            if resolved_keying == "color":
                rgb = np.array(cell.cell_image.convert("RGB"))
                mask = masking.flood_fill_mask(rgb, bg_tolerance)
            else:
                mask = masking.alpha_passthrough(cell.cell_image)
            Image.fromarray(mask, mode="L").save(dump_masks / f"mask_r{cell.row}c{cell.col}.png")

    if dump_labels is not None:
        if label_fraction is not None:
            resolved_fraction = label_fraction
        else:
            detected, confidence = geometry.detect_label_fraction(sheet_image, rows, cols)
            resolved_fraction = detected if confidence >= 0.5 else 0.22
        dump_labels.mkdir(parents=True, exist_ok=True)
        for cell in cells:
            _, label_band = geometry.split_label_band(cell.cell_image, resolved_fraction)
            label_band.save(dump_labels / f"label_r{cell.row}c{cell.col}.png")

    raise NotImplementedError("pipeline lands in milestone 1.5")


if __name__ == "__main__":
    app()
