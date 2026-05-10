"""Manifest record assembly and JSON serialization."""

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

ResolvedLabelsMode = Literal["on", "off"]
ResolvedKeyingMode = Literal["color", "alpha"]
MarginSource = Literal["detected", "explicit"]


def derive_filename(
    row: int,
    col: int,
    resolved_labels: ResolvedLabelsMode,
    slug: str | None,
) -> str:
    """Derive a per-cell PNG filename from the resolved labels mode and OCR slug.

    Unlabeled sheets emit `r{row}c{col}.png`. Labeled sheets emit
    `{slug}_r{row}c{col}.png` for cells with a confident slug, falling back
    to `cell_r{row}c{col}.png` when the slug is empty or below threshold.
    """
    if resolved_labels == "off":
        return f"r{row}c{col}.png"
    if slug:
        return f"{slug}_r{row}c{col}.png"
    return f"cell_r{row}c{col}.png"


def build_cell_record(
    file: str,
    row: int,
    col: int,
    source_bbox: tuple[int, int, int, int],
    label: str | None = None,
    label_confidence: int | None = None,
) -> dict[str, Any]:
    """Build a per-cell manifest entry; omit `label`/`label_confidence` when absent."""
    record: dict[str, Any] = {
        "file": file,
        "row": row,
        "col": col,
        "source_bbox": list(source_bbox),
    }
    if label is not None:
        record["label"] = label
        record["label_confidence"] = int(label_confidence) if label_confidence is not None else 0
    return record


def build_manifest(
    source_path: str | Path,
    source_bytes: bytes,
    rows: int,
    cols: int,
    margin: tuple[int, int, int, int],
    margin_source: MarginSource,
    resolved_labels: ResolvedLabelsMode,
    resolved_keying: ResolvedKeyingMode,
    label_fraction: float | None,
    cells: list[dict[str, Any]],
) -> dict[str, Any]:
    """Assemble the full manifest dict in spec key order.

    `source.path` is the basename of `source_path`; `source.sha256` is computed
    from `source_bytes`. `margin` is `(top, right, bottom, left)`;
    `margin_source` records whether the values were detected or supplied
    explicitly. `label_fraction` is included only when `resolved_labels == "on"`.
    """
    top, right, bottom, left = margin
    manifest: dict[str, Any] = {
        "source": {
            "path": Path(source_path).name,
            "sha256": hashlib.sha256(source_bytes).hexdigest(),
        },
        "grid": {"rows": rows, "cols": cols},
        "margin": {
            "top": top,
            "right": right,
            "bottom": bottom,
            "left": left,
            "source": margin_source,
        },
        "labels": resolved_labels,
        "keying": resolved_keying,
    }
    if resolved_labels == "on":
        manifest["label_fraction"] = label_fraction
    manifest["cells"] = cells
    return manifest


def write_manifest(manifest: dict[str, Any], out_dir: Path) -> None:
    """Serialize `manifest` to `out_dir/manifest.json` with stable formatting."""
    out_dir.mkdir(parents=True, exist_ok=True)
    text = json.dumps(manifest, indent=2, sort_keys=False, ensure_ascii=True)
    (out_dir / "manifest.json").write_text(text + "\n")
