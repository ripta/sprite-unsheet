"""Shared helpers for golden-file tests against the reference sprite sheets."""

import copy
import hashlib
import json
import re
from pathlib import Path

from typer.testing import CliRunner

from sprite_unsheet.cli import app

GOLDENS_ROOT = Path(__file__).parent / "goldens"
EXAMPLES_ROOT = Path(__file__).parent.parent / "examples"
FIXTURES_ROOT = Path(__file__).parent / "fixtures"
SHA256_PLACEHOLDER = "<sha256>"

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def run_cli(
    tmp_path: Path,
    fixture_name: str,
    rows: int,
    cols: int,
    extra_args: tuple[str, ...] = (),
    fixture_root: Path = EXAMPLES_ROOT,
) -> Path:
    """Invoke the sprite-unsheet CLI against a reference fixture; return the output dir."""
    out_dir = tmp_path / "out"
    args = [
        str(fixture_root / fixture_name),
        "--rows",
        str(rows),
        "--cols",
        str(cols),
        "--out",
        str(out_dir),
        *extra_args,
    ]
    runner = CliRunner()
    result = runner.invoke(app, args)
    assert result.exit_code == 0, (
        f"CLI exited {result.exit_code} for {fixture_name}: {result.stdout}"
    )
    return out_dir


def read_manifest(out_dir: Path) -> dict:
    """Load `manifest.json` from `out_dir`."""
    return json.loads((out_dir / "manifest.json").read_text())


def compute_png_digests(out_dir: Path) -> dict[str, str]:
    """Return `{filename: sha256}` for every PNG in `out_dir`, sorted by filename."""
    return {
        png.name: hashlib.sha256(png.read_bytes()).hexdigest()
        for png in sorted(out_dir.glob("*.png"))
    }


def normalize_manifest_for_golden(manifest: dict) -> dict:
    """Deep-copy and replace `source.sha256` with the golden placeholder."""
    normalized = copy.deepcopy(manifest)
    normalized["source"]["sha256"] = SHA256_PLACEHOLDER
    return normalized


def assert_real_sha256_present(manifest: dict, fixture_path: Path) -> None:
    """Assert the manifest's real `source.sha256` matches the fixture bytes."""
    actual = manifest["source"]["sha256"]
    assert _SHA256_RE.match(actual), f"source.sha256 is not 64-char lowercase hex: {actual!r}"
    expected = hashlib.sha256(fixture_path.read_bytes()).hexdigest()
    assert actual == expected, f"source.sha256 mismatch for {fixture_path.name}"


def write_pixel_locked_golden(golden_dir: Path, out_dir: Path) -> None:
    """Write `manifest.json`, `filenames.txt`, and `digests.json` under `golden_dir`."""
    golden_dir.mkdir(parents=True, exist_ok=True)
    normalized = normalize_manifest_for_golden(read_manifest(out_dir))
    manifest_text = json.dumps(normalized, indent=2, sort_keys=False, ensure_ascii=True)
    (golden_dir / "manifest.json").write_text(manifest_text + "\n")
    filenames = sorted(p.name for p in out_dir.glob("*.png"))
    (golden_dir / "filenames.txt").write_text("\n".join(filenames) + "\n")
    digests = compute_png_digests(out_dir)
    (golden_dir / "digests.json").write_text(json.dumps(digests, indent=2, sort_keys=True) + "\n")


def assert_pixel_locked_golden(golden_dir: Path, out_dir: Path) -> None:
    """Assert filenames, normalized manifest, and per-PNG digests match the golden."""
    expected_filenames = (golden_dir / "filenames.txt").read_text().splitlines()
    actual_filenames = sorted(p.name for p in out_dir.glob("*.png"))
    assert actual_filenames == expected_filenames

    expected_manifest = json.loads((golden_dir / "manifest.json").read_text())
    actual_manifest = normalize_manifest_for_golden(read_manifest(out_dir))
    assert actual_manifest == expected_manifest

    expected_digests = json.loads((golden_dir / "digests.json").read_text())
    actual_digests = compute_png_digests(out_dir)
    assert actual_digests == expected_digests
