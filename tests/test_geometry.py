"""Unit tests for sheet-to-cell slicing and label-band geometry."""

import numpy as np
import pytest
from PIL import Image

from sprite_unsheet.errors import SliceError
from sprite_unsheet.geometry import (
    detect_margins,
    slice_cells,
    split_label_band,
)


def _blank(width: int, height: int) -> Image.Image:
    return Image.new("RGB", (width, height))


def _with_margin(
    top: int,
    right: int,
    bottom: int,
    left: int,
    inner_w: int,
    inner_h: int,
    *,
    bg: tuple[int, int, int] = (0, 0, 0),
    fg: tuple[int, int, int] = (255, 255, 255),
) -> Image.Image:
    """Build a synthetic sheet whose border matches the corner color and whose
    inner region diverges by enough to clear `BG_DIVERGENCE`.
    """
    width = left + inner_w + right
    height = top + inner_h + bottom
    img = Image.new("RGB", (width, height), bg)
    arr = np.array(img)
    arr[top : top + inner_h, left : left + inner_w] = fg
    return Image.fromarray(arr)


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


def test_detect_margins_zero_for_edge_to_edge_content() -> None:
    img = _with_margin(0, 0, 0, 0, 32, 32)
    assert detect_margins(img) == (0, 0, 0, 0)


@pytest.mark.parametrize(
    ("top", "right", "bottom", "left"),
    [
        (4, 0, 0, 0),
        (13, 0, 0, 19),
        (5, 7, 9, 11),
        (1, 1, 1, 1),
    ],
)
def test_detect_margins_finds_asymmetric_margin(
    top: int, right: int, bottom: int, left: int
) -> None:
    img = _with_margin(top, right, bottom, left, 40, 40)
    assert detect_margins(img) == (top, right, bottom, left)


def test_detect_margins_uniform_image_returns_zero_margins() -> None:
    img = _blank(32, 32)
    assert detect_margins(img) == (0, 0, 0, 0)


def test_detect_margins_ignores_single_pixel_edge_noise() -> None:
    """A lone diverged pixel near an edge should not collapse the margin.

    Hyottoko has one anomalous pixel at the bottom-right corner that an
    `any()`-based scan classifies as content, dragging the detected
    right and bottom margins to zero. The count-floor filters it.
    """
    img = _with_margin(5, 5, 5, 5, 32, 32)
    arr = np.array(img)
    height, width = arr.shape[:2]
    arr[height - 1, width - 1] = (255, 255, 255)
    noisy = Image.fromarray(arr)
    assert detect_margins(noisy) == (5, 5, 5, 5)


def test_detect_margins_rgba_transparent_corner_returns_zero_margins() -> None:
    """Alpha-keyed sheets pack each sprite with its own transparent padding;
    scanning would mistake per-cell padding for sheet margin, so the
    heuristic bails out when the corner pixel is fully transparent."""
    arr = np.zeros((32, 32, 4), dtype=np.uint8)
    arr[8:24, 8:24, :3] = 255
    arr[8:24, 8:24, 3] = 255
    img = Image.fromarray(arr, mode="RGBA")
    assert detect_margins(img) == (0, 0, 0, 0)


def test_slice_cells_respects_explicit_margin() -> None:
    width, height = 1408, 768
    rows, cols = 6, 10
    margin = (13, 0, 0, 19)
    top, right, bottom, left = margin
    inner_w = width - left - right
    inner_h = height - top - bottom

    coverage = np.zeros((height, width), dtype=np.int32)
    for cell in slice_cells(_blank(width, height), rows, cols, margin=margin):
        x0, y0, x1, y1 = cell.bbox
        assert left <= x0 < x1 <= width - right
        assert top <= y0 < y1 <= height - bottom
        coverage[y0:y1, x0:x1] += 1

    inner = coverage[top : top + inner_h, left : left + inner_w]
    assert inner.min() == 1
    assert inner.max() == 1
    assert coverage.sum() == inner_w * inner_h


def test_slice_cells_explicit_margin_overrides_detection() -> None:
    img = _with_margin(4, 0, 0, 0, 40, 40)
    assert detect_margins(img) == (4, 0, 0, 0)

    cells = list(slice_cells(img, rows=2, cols=2, margin=(0, 0, 0, 0)))
    width, height = img.size
    expected_x = [c * width // 2 for c in range(3)]
    expected_y = [r * height // 2 for r in range(3)]
    for r in range(2):
        for c in range(2):
            cell = cells[r * 2 + c]
            assert cell.bbox == (expected_x[c], expected_y[r], expected_x[c + 1], expected_y[r + 1])


@pytest.mark.parametrize(
    ("width", "height", "rows", "cols", "margin"),
    [
        (16, 16, 1, 1, (8, 0, 8, 0)),  # inner 16x0
        (16, 16, 6, 10, (1, 0, 0, 7)),  # inner 9x15, too narrow for 10 cols
        (16, 16, 17, 1, (0, 0, 0, 0)),  # inner 16x16, too short for 17 rows
    ],
)
def test_slice_cells_rejects_inner_region_too_small_for_grid(
    width: int, height: int, rows: int, cols: int, margin: tuple[int, int, int, int]
) -> None:
    with pytest.raises(SliceError):
        list(slice_cells(_blank(width, height), rows, cols, margin=margin))


@pytest.mark.parametrize(
    "margin",
    [
        (-1, 0, 0, 0),
        (0, -1, 0, 0),
        (0, 0, -1, 0),
        (0, 0, 0, -1),
        (10, 0, 10, 0),  # top + bottom == height, leaves zero inner height
        (0, 9, 0, 8),  # right + left > width
    ],
)
def test_slice_cells_rejects_negative_or_oversized_margin(
    margin: tuple[int, int, int, int],
) -> None:
    with pytest.raises(SliceError):
        list(slice_cells(_blank(16, 20), rows=2, cols=2, margin=margin))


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
