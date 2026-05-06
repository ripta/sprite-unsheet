# sprite-unsheet

Slice a sprite sheet into one transparent PNG per cell, with an optional
OCR-derived label per filename and a JSON manifest describing the run.

## Requirements

- Python 3.13 (managed via `uv`).
- Tesseract OCR. Install with `brew install tesseract` on macOS.

## Quick start

```sh
uv run sprite-unsheet path/to/sheet.png --rows 6 --cols 10 --out out/
```

See `uv run sprite-unsheet --help` for the full flag list.
