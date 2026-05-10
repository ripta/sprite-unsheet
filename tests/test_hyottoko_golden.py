"""Smoke test for examples/hyottoko.png (labeled + color branch).

Pixel-lock and real-sha256 assertions are transitionally removed; they are
restored under SPRITE-008 after margin-aware slicing lands. See
`spec/proposals/SPRITE-008-margin-aware-slicing.md`.
"""

from pathlib import Path

from golden_helpers import read_manifest, run_cli

FIXTURE = "hyottoko.png"
ROWS = 6
COLS = 10


def test_hyottoko_golden(tmp_path: Path) -> None:
    out_dir = run_cli(tmp_path, FIXTURE, ROWS, COLS)

    pngs = sorted(out_dir.glob("*.png"))
    assert len(pngs) == ROWS * COLS, f"expected {ROWS * COLS} PNGs, got {len(pngs)}"
    assert (out_dir / "manifest.json").is_file()
    all_files = sorted(p.name for p in out_dir.iterdir())
    expected_files = sorted([p.name for p in pngs] + ["manifest.json"])
    assert all_files == expected_files, f"unexpected output files: {all_files}"

    manifest = read_manifest(out_dir)
    assert set(manifest.keys()) == {
        "source",
        "grid",
        "margin",
        "labels",
        "keying",
        "label_fraction",
        "cells",
    }
    assert set(manifest["source"].keys()) == {"path", "sha256"}
    assert manifest["grid"] == {"rows": ROWS, "cols": COLS}
    assert manifest["labels"] == "on"
    assert manifest["keying"] == "color"
    assert isinstance(manifest["label_fraction"], float)

    cells = manifest["cells"]
    assert isinstance(cells, list)
    assert len(cells) == ROWS * COLS
    required_keys = {"file", "row", "col", "source_bbox"}
    allowed_keys = required_keys | {"label", "label_confidence"}
    for cell in cells:
        keys = set(cell.keys())
        assert required_keys <= keys
        assert keys <= allowed_keys
