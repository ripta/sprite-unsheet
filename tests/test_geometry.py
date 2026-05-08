"""Unit tests for sheet-to-cell slicing and label-band geometry."""

import numpy as np
import pytest
from PIL import Image

from sprite_unsheet.errors import SliceError
from sprite_unsheet.geometry import (
    slice_cells,
    split_label_band,
)


def _blank(width: int, height: int) -> Image.Image:
    return Image.new("RGB", (width, height))


@pytest.mark.parametrize(
    ("width", "height", "rows", "cols"),
    [
        (16, 16, 4, 4),
        (1408, 768, 6, 10),
        (1210, 864, 5, 7),
        (1210, 864, 7, 5),
    ],
)
def test_slice_cells_count_and_coverage(width: int, height: int, rows: int, cols: int) -> None:
    cells = list(slice_cells(_blank(width, height), rows, cols))
    assert len(cells) == rows * cols

    expected_x_edges = [c * width // cols for c in range(cols + 1)]
    expected_y_edges = [r * height // rows for r in range(rows + 1)]

    for r in range(rows):
        for c in range(cols):
            cell = cells[r * cols + c]
            assert cell.row == r
            assert cell.col == c
            x0, y0, x1, y1 = cell.bbox
            assert (x0, y0, x1, y1) == (
                expected_x_edges[c],
                expected_y_edges[r],
                expected_x_edges[c + 1],
                expected_y_edges[r + 1],
            )
            assert cell.cell_image.size == (x1 - x0, y1 - y0)


def test_slice_cells_pixel_coverage_property() -> None:
    width, height = 1408, 768
    rows, cols = 6, 10

    coverage = np.zeros((height, width), dtype=np.int32)
    for cell in slice_cells(_blank(width, height), rows, cols):
        x0, y0, x1, y1 = cell.bbox
        coverage[y0:y1, x0:x1] += 1

    assert coverage.min() == 1
    assert coverage.max() == 1


@pytest.mark.parametrize(
    ("rows", "cols"),
    [(0, 4), (4, 0), (-1, 4), (4, -1)],
)
def test_slice_cells_rejects_bad_grid(rows: int, cols: int) -> None:
    with pytest.raises(SliceError):
        list(slice_cells(_blank(16, 16), rows, cols))


def test_slice_cells_rejects_undersized_sheet() -> None:
    with pytest.raises(SliceError):
        list(slice_cells(_blank(3, 3), 5, 5))


@pytest.mark.parametrize(
    ("fraction", "expected_glyph_h", "expected_label_h"),
    [
        (0.22, 78, 22),
        (0.0, 100, 0),
        (1.0, 0, 100),
        (0.5, 50, 50),
    ],
)
def test_split_label_band_heights(
    fraction: float, expected_glyph_h: int, expected_label_h: int
) -> None:
    cell = _blank(40, 100)
    glyph, label = split_label_band(cell, fraction)
    assert glyph.size == (40, expected_glyph_h)
    assert label.size == (40, expected_label_h)


def test_split_label_band_one_pixel_cell() -> None:
    cell = _blank(10, 1)
    glyph, label = split_label_band(cell, 0.5)
    assert glyph.height + label.height == 1


@pytest.mark.parametrize("fraction", [-0.01, 1.01, -1.0, 2.0])
def test_split_label_band_rejects_bad_fraction(fraction: float) -> None:
    with pytest.raises(SliceError):
        split_label_band(_blank(10, 10), fraction)
