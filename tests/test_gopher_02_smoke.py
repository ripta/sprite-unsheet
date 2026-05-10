"""Schema-only smoke test for examples/gopher-02.png.

Pipeline runs to completion and produces a structurally valid manifest plus the
expected file count. Per-cell pixel digests are deliberately not asserted; the
fixture exercises the same unlabeled+color branch as `gopher-01.png`, which
already pixel-locks that path.
"""

from pathlib import Path

from golden_helpers import read_manifest, run_cli

FIXTURE = "gopher-02.png"
ROWS = 5
COLS = 7


def test_gopher_02_smoke(tmp_path: Path) -> None:
    out_dir = run_cli(tmp_path, FIXTURE, ROWS, COLS)

    pngs = sorted(out_dir.glob("*.png"))
    assert len(pngs) == ROWS * COLS, f"expected {ROWS * COLS} PNGs, got {len(pngs)}"
    assert (out_dir / "manifest.json").is_file()
    all_files = sorted(p.name for p in out_dir.iterdir())
    expected_files = sorted([p.name for p in pngs] + ["manifest.json"])
    assert all_files == expected_files, f"unexpected output files: {all_files}"

    manifest = read_manifest(out_dir)
    assert set(manifest.keys()) == {"source", "grid", "margin", "labels", "keying", "cells"}
    assert set(manifest["source"].keys()) == {"path", "sha256"}
    assert manifest["grid"] == {"rows": ROWS, "cols": COLS}

    cells = manifest["cells"]
    assert isinstance(cells, list)
    assert len(cells) == ROWS * COLS
    for cell in cells:
        assert set(cell.keys()) == {"file", "row", "col", "source_bbox"}
