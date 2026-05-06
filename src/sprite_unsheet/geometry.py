"""Sheet-to-cell slicing and label-band geometry."""

from collections.abc import Iterator
from typing import NamedTuple

import numpy as np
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


def detect_label_fraction(sheet: Image.Image, rows: int, cols: int) -> tuple[float, float]:
    """Detect the label-band fraction via horizontal-intensity projection.

    Averages the bottom half of every cell row into a single 1D intensity
    profile, locates the dominant intensity transition, and reports it as a
    fraction of cell height. Confidence is the peak gradient relative to the
    median gradient, in `[0.0, 1.0]`. Callers compare against their own
    threshold and fall back to a default fraction on weak signal.
    """
    if rows < 1 or cols < 1:
        raise SliceError(f"rows and cols must be >= 1, got rows={rows}, cols={cols}")

    width, height = sheet.size
    if width < cols or height < rows:
        raise SliceError(f"sheet {width}x{height} too small for {rows}x{cols} grid")

    gray = np.asarray(sheet.convert("L"), dtype=np.float32)
    cell_h = height // rows

    profiles: list[np.ndarray] = []
    for r in range(rows):
        y0 = r * height // rows
        y1 = (r + 1) * height // rows
        y_bot = y0 + (y1 - y0) // 2
        if y_bot >= y1:
            continue
        strip = gray[y_bot:y1, :]
        profiles.append(strip.mean(axis=1))

    if not profiles:
        return 0.0, 0.0

    common_len = min(p.shape[0] for p in profiles)
    if common_len < 2:
        return 0.0, 0.0

    aligned = np.stack([p[:common_len] for p in profiles], axis=0)
    signal = aligned.mean(axis=0)

    diffs = np.abs(np.diff(signal))
    peak_idx = int(np.argmax(diffs))
    peak_value = float(diffs[peak_idx])
    median_diff = float(np.median(diffs))

    confidence = peak_value / (peak_value + median_diff + 1e-6)
    confidence = max(0.0, min(1.0, confidence))

    label_pixels = common_len - peak_idx
    fraction = label_pixels / cell_h
    fraction = max(0.0, min(1.0, fraction))

    return fraction, confidence
