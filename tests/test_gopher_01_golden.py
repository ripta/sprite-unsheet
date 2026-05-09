"""Pixel-locked golden test for examples/gopher-01.png (unlabeled + color branch)."""

from pathlib import Path

from golden_helpers import (
    EXAMPLES_ROOT,
    GOLDENS_ROOT,
    assert_pixel_locked_golden,
    assert_real_sha256_present,
    read_manifest,
    run_cli,
    write_pixel_locked_golden,
)

FIXTURE = "gopher-01.png"
ROWS = 5
COLS = 7
GOLDEN_DIR = GOLDENS_ROOT / "gopher-01"


def test_gopher_01_golden(tmp_path: Path, update_golden: bool) -> None:
    out_dir = run_cli(tmp_path, FIXTURE, ROWS, COLS)

    manifest = read_manifest(out_dir)
    assert_real_sha256_present(manifest, EXAMPLES_ROOT / FIXTURE)
    assert manifest["labels"] == "off"
    assert manifest["keying"] == "color"

    if update_golden:
        write_pixel_locked_golden(GOLDEN_DIR, out_dir)
        return

    assert_pixel_locked_golden(GOLDEN_DIR, out_dir)
