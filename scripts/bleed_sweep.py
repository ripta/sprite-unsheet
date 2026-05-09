"""Sweep `--bg-tolerance` across reference fixtures and build contact sheets.

Investigation aid for the foreground-bleed defect class. Runs the CLI at a
range of tolerance values against each fixture, then composites one contact
sheet per fixture: rows are cells, columns are tolerance values. Transparent
cells are composited over a neutral gray so transparency is visible.

Outputs land in `tmp/bleed-sweep/`. Re-running skips fixture/tolerance pairs
whose output directory already contains PNGs.
"""

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent
EXAMPLES = REPO / "examples"
SWEEP_ROOT = REPO / "tmp" / "bleed-sweep"

FIXTURES: tuple[tuple[str, int, int], ...] = (
    ("gopher-01", 5, 7),
    ("gopher-02", 5, 7),
    ("hyottoko", 6, 10),
)
TOLERANCES: tuple[int, ...] = (4, 8, 12, 16, 20, 24, 32)

CONTACT_BG = (96, 96, 96)
LABEL_FILL = (240, 240, 240)
HEADER_HEIGHT = 22
LABEL_WIDTH = 64


def run_sweep() -> None:
    for name, rows, cols in FIXTURES:
        fixture_root = SWEEP_ROOT / name
        for tol in TOLERANCES:
            out_dir = fixture_root / f"tol-{tol:02d}"
            if (out_dir / "manifest.json").is_file():
                print(f"  skip {name} tol={tol}")
                continue
            print(f"  run  {name} tol={tol}")
            subprocess.run(
                [
                    "uv",
                    "run",
                    "sprite-unsheet",
                    str(EXAMPLES / f"{name}.png"),
                    "--rows",
                    str(rows),
                    "--cols",
                    str(cols),
                    "--out",
                    str(out_dir),
                    "--bg-tolerance",
                    str(tol),
                ],
                check=True,
                cwd=REPO,
            )


def _index_cells(out_dir: Path) -> dict[tuple[int, int], str]:
    """Return `{(row, col): filename}` for an output directory.

    Reads `manifest.json` so labeled and unlabeled outputs are both indexed
    under the same coordinate keys.
    """
    manifest = json.loads((out_dir / "manifest.json").read_text())
    return {(c["row"], c["col"]): c["file"] for c in manifest["cells"]}


def build_contact(name: str) -> None:
    fixture_root = SWEEP_ROOT / name
    indices = {tol: _index_cells(fixture_root / f"tol-{tol:02d}") for tol in TOLERANCES}
    coords = sorted(indices[TOLERANCES[0]].keys())
    if not coords:
        print(f"  no cells for {name}, skipping")
        return

    sample_path = fixture_root / f"tol-{TOLERANCES[0]:02d}" / indices[TOLERANCES[0]][coords[0]]
    cw, ch = Image.open(sample_path).size

    n_rows = len(coords)
    n_cols = len(TOLERANCES)
    sheet_w = LABEL_WIDTH + n_cols * cw
    sheet_h = HEADER_HEIGHT + n_rows * ch

    sheet = Image.new("RGB", (sheet_w, sheet_h), CONTACT_BG)
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for ci, tol in enumerate(TOLERANCES):
        x = LABEL_WIDTH + ci * cw + 4
        draw.text((x, 4), f"tol={tol}", fill=LABEL_FILL, font=font)

    strips_dir = fixture_root / "strips"
    strips_dir.mkdir(exist_ok=True)

    for ri, coord in enumerate(coords):
        y = HEADER_HEIGHT + ri * ch
        draw.text((4, y + ch // 2 - 6), f"r{coord[0]}c{coord[1]}", fill=LABEL_FILL, font=font)
        for ci, tol in enumerate(TOLERANCES):
            filename = indices[tol].get(coord)
            if filename is None:
                continue
            cell_path = fixture_root / f"tol-{tol:02d}" / filename
            cell_img = Image.open(cell_path).convert("RGBA")
            tile = Image.new("RGBA", cell_img.size, CONTACT_BG + (255,))
            tile.alpha_composite(cell_img)
            sheet.paste(tile.convert("RGB"), (LABEL_WIDTH + ci * cw, y))

        _write_strip(sheet, strips_dir, coord, y, ch, sheet_w)

    out_path = SWEEP_ROOT / f"{name}-contact.png"
    sheet.save(out_path)
    print(f"  wrote {out_path} ({sheet_w}x{sheet_h}) and {len(coords)} strips under {strips_dir}")


def _write_strip(
    sheet: Image.Image,
    strips_dir: Path,
    coord: tuple[int, int],
    y: int,
    cell_h: int,
    sheet_w: int,
) -> None:
    """Crop the header band + a single cell row out of the contact sheet."""
    header_band = sheet.crop((0, 0, sheet_w, HEADER_HEIGHT))
    row_band = sheet.crop((0, y, sheet_w, y + cell_h))
    strip = Image.new("RGB", (sheet_w, HEADER_HEIGHT + cell_h), CONTACT_BG)
    strip.paste(header_band, (0, 0))
    strip.paste(row_band, (0, HEADER_HEIGHT))
    out_path = strips_dir / f"r{coord[0]}c{coord[1]}.png"
    strip.save(out_path)


def main() -> None:
    SWEEP_ROOT.mkdir(parents=True, exist_ok=True)
    print("running sweep...")
    run_sweep()
    print("building contact sheets...")
    for name, _, _ in FIXTURES:
        build_contact(name)


if __name__ == "__main__":
    main()
