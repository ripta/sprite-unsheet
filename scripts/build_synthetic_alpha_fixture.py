"""Build the synthetic alpha-bearing fixture committed at tests/fixtures/synth-alpha-2x2.png."""

from pathlib import Path

import numpy as np
from PIL import Image

CELL = 64
ROWS = 2
COLS = 2
MARGIN = 12

# Row-major: (0,0), (0,1), (1,0), (1,1).
PALETTE: tuple[tuple[int, int, int], ...] = (
    (220, 38, 38),
    (22, 163, 74),
    (37, 99, 235),
    (234, 179, 8),
)

OUT_PATH = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "synth-alpha-2x2.png"


def build() -> Image.Image:
    height = ROWS * CELL
    width = COLS * CELL
    arr = np.zeros((height, width, 4), dtype=np.uint8)

    for row in range(ROWS):
        for col in range(COLS):
            color = PALETTE[row * COLS + col]
            y0 = row * CELL + MARGIN
            y1 = (row + 1) * CELL - MARGIN
            x0 = col * CELL + MARGIN
            x1 = (col + 1) * CELL - MARGIN
            arr[y0:y1, x0:x1, 0:3] = color
            arr[y0:y1, x0:x1, 3] = 255

    return Image.fromarray(arr, mode="RGBA")


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    image = build()
    # Freeze compress_level so re-runs are byte-equal.
    image.save(OUT_PATH, format="PNG", optimize=False, compress_level=6)
    print(f"wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
