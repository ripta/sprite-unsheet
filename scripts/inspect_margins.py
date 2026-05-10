"""Detect and visualize sprite-sheet margins for the reference fixtures.

Diagnostic aid for SPRITE-008 (margin-aware slicing). Scans each fixture
for the smallest top/right/bottom/left bands of pixels that match the
top-left corner color within `BG_DIVERGENCE`, then writes an overlay PNG
under `tmp/inspect-margins/` showing the detected margin rectangle in red
and the implied cell grid in green. Re-run after changing the heuristic
or after adding new fixtures.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parent.parent
EXAMPLES = REPO / "examples"
OUT_ROOT = REPO / "tmp" / "inspect-margins"

FIXTURES: tuple[tuple[str, int, int], ...] = (
    ("gopher-01", 5, 7),
    ("gopher-02", 5, 7),
    ("hyottoko", 6, 10),
)

BG_DIVERGENCE = 15
MIN_CONTENT_PIXELS = 2


def detect_margins(arr: np.ndarray) -> tuple[int, int, int, int]:
    """Return `(top, right, bottom, left)` margins in pixels.

    A row or column counts as background when fewer than
    `MIN_CONTENT_PIXELS` pixels diverge from the top-left corner pixel
    by more than `BG_DIVERGENCE` per channel; the count-floor filters
    single-pixel edge noise. Mirrors `sprite_unsheet.geometry.detect_margins`.
    """
    height, width = arr.shape[:2]
    corner = arr[0, 0].astype(np.int32)
    diffs = np.abs(arr.astype(np.int32) - corner).max(axis=2)
    content = diffs > BG_DIVERGENCE
    row_has_content = content.sum(axis=1) >= MIN_CONTENT_PIXELS
    col_has_content = content.sum(axis=0) >= MIN_CONTENT_PIXELS
    top = int(np.argmax(row_has_content))
    bottom_idx = int(height - 1 - np.argmax(row_has_content[::-1]))
    left = int(np.argmax(col_has_content))
    right_idx = int(width - 1 - np.argmax(col_has_content[::-1]))
    return top, width - 1 - right_idx, height - 1 - bottom_idx, left


def write_overlay(
    name: str,
    rows: int,
    cols: int,
    margins: tuple[int, int, int, int],
) -> Path:
    img = Image.open(EXAMPLES / f"{name}.png").convert("RGBA")
    width, height = img.size
    top, right, bottom, left = margins
    inner_w = width - left - right
    inner_h = height - top - bottom
    draw = ImageDraw.Draw(img)
    draw.rectangle(
        (left, top, width - right - 1, height - bottom - 1),
        outline=(255, 0, 0, 255),
        width=2,
    )
    for r in range(rows + 1):
        y = top + round(r * inner_h / rows)
        draw.line((left, y, width - right - 1, y), fill=(0, 255, 0, 255), width=1)
    for c in range(cols + 1):
        x = left + round(c * inner_w / cols)
        draw.line((x, top, x, height - bottom - 1), fill=(0, 255, 0, 255), width=1)
    out_path = OUT_ROOT / f"{name}-overlay.png"
    img.save(out_path)
    return out_path


def main() -> None:
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    print(f"{'fixture':<14}  size         T    R    B    L")
    for name, rows, cols in FIXTURES:
        arr = np.array(Image.open(EXAMPLES / f"{name}.png").convert("RGB"))
        margins = detect_margins(arr)
        height, width = arr.shape[:2]
        top, right, bottom, left = margins
        print(
            f"{name:<14}  {width:4d}x{height:<4d}   "
            f"{top:3d}  {right:3d}  {bottom:3d}  {left:3d}"
        )
        overlay = write_overlay(name, rows, cols, margins)
        print(f"  overlay -> {overlay}")


if __name__ == "__main__":
    main()
