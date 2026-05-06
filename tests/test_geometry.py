"""Unit tests for sheet-to-cell slicing and label-band geometry."""

import numpy as np
import pytest
from PIL import Image

from sprite_unsheet.errors import SliceError
from sprite_unsheet.geometry import (
    detect_label_fraction,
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


def _synthetic_labeled_sheet(
    rows: int, cols: int, cell_w: int, cell_h: int, label_fraction: float
) -> Image.Image:
    """Build a sheet where each cell has a glyph region, a dark gap, and a bright label strip."""
    width = cell_w * cols
    height = cell_h * rows
    array = np.zeros((height, width), dtype=np.uint8)

    label_h = round(cell_h * label_fraction)
    gap_h = max(1, label_h // 4)
    glyph_bottom = cell_h - label_h
    gap_top = glyph_bottom - gap_h

    for r in range(rows):
        y0 = r * cell_h
        glyph_band_top = y0
        glyph_band_bot = y0 + gap_top
        gap_band_bot = y0 + glyph_bottom
        label_band_bot = y0 + cell_h
        array[glyph_band_top:glyph_band_bot, :] = 128
        array[glyph_band_bot:gap_band_bot, :] = 0
        array[gap_band_bot:label_band_bot, :] = 240

    return Image.fromarray(array, mode="L")


@pytest.mark.parametrize("planted", [0.20, 0.22, 0.30])
def test_detect_label_fraction_clear_gap(planted: float) -> None:
    sheet = _synthetic_labeled_sheet(rows=6, cols=10, cell_w=80, cell_h=128, label_fraction=planted)
    fraction, confidence = detect_label_fraction(sheet, rows=6, cols=10)
    assert abs(fraction - planted) <= 0.05
    assert confidence >= 0.5


def test_detect_label_fraction_uniform_signal() -> None:
    sheet = Image.new("L", (1000, 600), color=128)
    _, confidence = detect_label_fraction(sheet, rows=6, cols=10)
    assert confidence < 0.5


def test_detect_label_fraction_rejects_bad_grid() -> None:
    sheet = _blank(100, 100)
    with pytest.raises(SliceError):
        detect_label_fraction(sheet, rows=0, cols=10)
    with pytest.raises(SliceError):
        detect_label_fraction(sheet, rows=10, cols=0)
    with pytest.raises(SliceError):
        detect_label_fraction(_blank(3, 3), rows=5, cols=5)
