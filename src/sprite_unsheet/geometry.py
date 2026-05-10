"""Sheet-to-cell slicing and label-band geometry."""

from collections.abc import Iterator
from typing import NamedTuple

import numpy as np
from PIL import Image

from .errors import SliceError

BG_DIVERGENCE = 15
MIN_CONTENT_PIXELS = 2


class CellSlice(NamedTuple):
    """A single cell carved out of a sprite sheet."""

    row: int
    col: int
    bbox: tuple[int, int, int, int]
    cell_image: Image.Image


def detect_margins(image: Image.Image) -> tuple[int, int, int, int]:
    """Return `(top, right, bottom, left)` margins around the cell grid.

    A row or column counts as background when fewer than
    `MIN_CONTENT_PIXELS` pixels diverge from the top-left corner pixel
    by more than `BG_DIVERGENCE` per RGB channel. The returned offsets
    locate the first content row/column from each edge. A fully-uniform
    image returns `(0, 0, 0, 0)`.

    The count-floor filters single-pixel edge noise. The hyottoko
    fixture has one anomalous pixel at the bottom-right corner that an
    `any()`-based scan would treat as a content row/col, collapsing the
    detected right and bottom margins to zero.

    When the source has an alpha channel and the corner pixel is fully
    transparent, the corner-color match is meaningless: alpha-keyed
    sheets pack each sprite with its own transparent padding, and
    scanning would mistake per-cell padding for sheet margin. In that
    case the heuristic bails out and returns `(0, 0, 0, 0)`.
    """
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = np.array(image.convert("RGBA"))
        if rgba[0, 0, 3] == 0:
            return 0, 0, 0, 0
    arr = np.array(image.convert("RGB"))
    height, width = arr.shape[:2]
    corner = arr[0, 0].astype(np.int32)
    diffs = np.abs(arr.astype(np.int32) - corner).max(axis=2)
    content = diffs > BG_DIVERGENCE
    row_has_content = content.sum(axis=1) >= MIN_CONTENT_PIXELS
    col_has_content = content.sum(axis=0) >= MIN_CONTENT_PIXELS
    if not row_has_content.any() or not col_has_content.any():
        return 0, 0, 0, 0
    top = int(np.argmax(row_has_content))
    bottom_idx = int(height - 1 - np.argmax(row_has_content[::-1]))
    left = int(np.argmax(col_has_content))
    right_idx = int(width - 1 - np.argmax(col_has_content[::-1]))
    return top, width - 1 - right_idx, height - 1 - bottom_idx, left


def slice_cells(
    image: Image.Image,
    rows: int,
    cols: int,
    margin: tuple[int, int, int, int] = (0, 0, 0, 0),
) -> Iterator[CellSlice]:
    """Yield row-major cell slices from a sprite sheet using floor-style boundaries.

    `margin` is `(top, right, bottom, left)` in pixels; cells tile the
    inner region `(left, top, width-right, height-bottom)`. The yielded
    `bbox` stays in original-sheet coordinates so callers can locate a
    cell back in the input.
    """
    if rows < 1 or cols < 1:
        raise SliceError(f"rows and cols must be >= 1, got rows={rows}, cols={cols}")

    top, right, bottom, left = margin
    if min(top, right, bottom, left) < 0:
        raise SliceError(f"margin components must be >= 0, got {margin}")

    width, height = image.size
    inner_w = width - left - right
    inner_h = height - top - bottom
    if inner_w < cols or inner_h < rows:
        raise SliceError(
            f"inner region {inner_w}x{inner_h} too small for {rows}x{cols} grid; "
            f"sheet {width}x{height} with margin {margin}"
        )

    for r in range(rows):
        y0 = top + r * inner_h // rows
        y1 = top + (r + 1) * inner_h // rows
        for c in range(cols):
            x0 = left + c * inner_w // cols
            x1 = left + (c + 1) * inner_w // cols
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
