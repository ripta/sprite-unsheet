"""Sheet-to-cell slicing and label-band geometry."""

from collections.abc import Iterator
from typing import NamedTuple

from PIL import Image

from .errors import SliceError


class CellSlice(NamedTuple):
    """A single cell carved out of a sprite sheet."""

    row: int
    col: int
    bbox: tuple[int, int, int, int]
    cell_image: Image.Image


def slice_cells(image: Image.Image, rows: int, cols: int) -> Iterator[CellSlice]:
    """Yield row-major cell slices from a sprite sheet using floor-style boundaries."""
    if rows < 1 or cols < 1:
        raise SliceError(f"rows and cols must be >= 1, got rows={rows}, cols={cols}")

    width, height = image.size
    if width < cols or height < rows:
        raise SliceError(
            f"sheet {width}x{height} too small for {rows}x{cols} grid; "
            "every cell must be at least 1x1"
        )

    for r in range(rows):
        y0 = r * height // rows
        y1 = (r + 1) * height // rows
        for c in range(cols):
            x0 = c * width // cols
            x1 = (c + 1) * width // cols
            bbox = (x0, y0, x1, y1)
            yield CellSlice(row=r, col=c, bbox=bbox, cell_image=image.crop(bbox))


def split_label_band(cell_image: Image.Image, fraction: float) -> tuple[Image.Image, Image.Image]:
    """Split a cell into (glyph_band, label_band); label_band is the bottom `fraction`."""
    if not 0.0 <= fraction <= 1.0:
        raise SliceError(f"fraction must be in [0.0, 1.0], got {fraction}")

    width = cell_image.width
    height = cell_image.height
    label_h = round(height * fraction)
    split_y = height - label_h

    glyph_band = cell_image.crop((0, 0, width, split_y))
    label_band = cell_image.crop((0, split_y, width, height))
    return glyph_band, label_band
