"""Pixel-locked golden test for tests/fixtures/synth-alpha-2x2.png (unlabeled + alpha branch)."""

from pathlib import Path

from golden_helpers import (
    FIXTURES_ROOT,
    GOLDENS_ROOT,
    assert_pixel_locked_golden,
    assert_real_sha256_present,
    read_manifest,
    run_cli,
    write_pixel_locked_golden,
)

FIXTURE = "synth-alpha-2x2.png"
ROWS = 2
COLS = 2
GOLDEN_DIR = GOLDENS_ROOT / "synth-alpha-2x2"


def test_synthetic_alpha_golden(tmp_path: Path, update_golden: bool) -> None:
    out_dir = run_cli(tmp_path, FIXTURE, ROWS, COLS, fixture_root=FIXTURES_ROOT)

    manifest = read_manifest(out_dir)
    assert_real_sha256_present(manifest, FIXTURES_ROOT / FIXTURE)
    assert manifest["labels"] == "off"
    assert manifest["keying"] == "alpha"

    if update_golden:
        write_pixel_locked_golden(GOLDEN_DIR, out_dir)
        return

    assert_pixel_locked_golden(GOLDEN_DIR, out_dir)
