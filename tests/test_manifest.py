"""Unit tests for manifest record assembly and JSON serialization."""

import hashlib
import json
from pathlib import Path

import pytest

from sprite_unsheet import manifest


@pytest.mark.parametrize(
    ("row", "col", "resolved_labels", "slug", "expected"),
    [
        (0, 0, "off", None, "r0c0.png"),
        (2, 5, "off", None, "r2c5.png"),
        (0, 0, "off", "ignored", "r0c0.png"),
        (0, 0, "on", "happy", "happy_r0c0.png"),
        (3, 4, "on", "kissing", "kissing_r3c4.png"),
        (0, 0, "on", None, "cell_r0c0.png"),
        (0, 0, "on", "", "cell_r0c0.png"),
        (12, 34, "on", "happy", "happy_r12c34.png"),
        (12, 34, "off", None, "r12c34.png"),
    ],
)
def test_derive_filename(
    row: int, col: int, resolved_labels: str, slug: str | None, expected: str
) -> None:
    assert manifest.derive_filename(row, col, resolved_labels, slug) == expected  # type: ignore[arg-type]


def test_build_cell_record_without_label() -> None:
    record = manifest.build_cell_record(
        file="r0c0.png",
        row=0,
        col=0,
        source_bbox=(0, 0, 100, 80),
    )
    assert record == {
        "file": "r0c0.png",
        "row": 0,
        "col": 0,
        "source_bbox": [0, 0, 100, 80],
    }
    assert list(record.keys()) == ["file", "row", "col", "source_bbox"]
    assert isinstance(record["source_bbox"], list)


def test_build_cell_record_with_label() -> None:
    record = manifest.build_cell_record(
        file="happy_r0c0.png",
        row=0,
        col=0,
        source_bbox=(0, 0, 140, 128),
        label="happy",
        label_confidence=96,
    )
    assert record == {
        "file": "happy_r0c0.png",
        "row": 0,
        "col": 0,
        "source_bbox": [0, 0, 140, 128],
        "label": "happy",
        "label_confidence": 96,
    }
    assert list(record.keys()) == [
        "file",
        "row",
        "col",
        "source_bbox",
        "label",
        "label_confidence",
    ]


def test_build_manifest_labels_on_includes_fraction() -> None:
    m = manifest.build_manifest(
        source_path="examples/hyottoko.png",
        source_bytes=b"fake",
        rows=6,
        cols=10,
        margin=(13, 0, 0, 19),
        margin_source="detected",
        resolved_labels="on",
        resolved_keying="color",
        label_fraction=0.22,
        cells=[],
    )
    assert m["source"] == {
        "path": "hyottoko.png",
        "sha256": hashlib.sha256(b"fake").hexdigest(),
    }
    assert m["grid"] == {"rows": 6, "cols": 10}
    assert m["margin"] == {
        "top": 13,
        "right": 0,
        "bottom": 0,
        "left": 19,
        "source": "detected",
    }
    assert m["labels"] == "on"
    assert m["keying"] == "color"
    assert m["label_fraction"] == 0.22
    assert m["cells"] == []
    assert list(m.keys()) == [
        "source",
        "grid",
        "margin",
        "labels",
        "keying",
        "label_fraction",
        "cells",
    ]


def test_build_manifest_labels_off_omits_fraction() -> None:
    m = manifest.build_manifest(
        source_path=Path("examples/gopher-01.png"),
        source_bytes=b"x",
        rows=5,
        cols=7,
        margin=(0, 0, 0, 0),
        margin_source="explicit",
        resolved_labels="off",
        resolved_keying="alpha",
        label_fraction=None,
        cells=[],
    )
    assert "label_fraction" not in m
    assert m["source"]["path"] == "gopher-01.png"
    assert m["margin"] == {
        "top": 0,
        "right": 0,
        "bottom": 0,
        "left": 0,
        "source": "explicit",
    }
    assert list(m.keys()) == ["source", "grid", "margin", "labels", "keying", "cells"]


def test_write_manifest_format(tmp_path: Path) -> None:
    sample = manifest.build_manifest(
        source_path="hyottoko.png",
        source_bytes=b"fake",
        rows=1,
        cols=1,
        margin=(13, 0, 0, 19),
        margin_source="detected",
        resolved_labels="on",
        resolved_keying="color",
        label_fraction=0.22,
        cells=[
            manifest.build_cell_record(
                file="happy_r0c0.png",
                row=0,
                col=0,
                source_bbox=(0, 0, 140, 128),
                label="happy",
                label_confidence=96,
            )
        ],
    )
    manifest.write_manifest(sample, tmp_path)

    written = (tmp_path / "manifest.json").read_text()
    expected = (
        "{\n"
        '  "source": {\n'
        '    "path": "hyottoko.png",\n'
        f'    "sha256": "{hashlib.sha256(b"fake").hexdigest()}"\n'
        "  },\n"
        '  "grid": {\n'
        '    "rows": 1,\n'
        '    "cols": 1\n'
        "  },\n"
        '  "margin": {\n'
        '    "top": 13,\n'
        '    "right": 0,\n'
        '    "bottom": 0,\n'
        '    "left": 19,\n'
        '    "source": "detected"\n'
        "  },\n"
        '  "labels": "on",\n'
        '  "keying": "color",\n'
        '  "label_fraction": 0.22,\n'
        '  "cells": [\n'
        "    {\n"
        '      "file": "happy_r0c0.png",\n'
        '      "row": 0,\n'
        '      "col": 0,\n'
        '      "source_bbox": [\n'
        "        0,\n"
        "        0,\n"
        "        140,\n"
        "        128\n"
        "      ],\n"
        '      "label": "happy",\n'
        '      "label_confidence": 96\n'
        "    }\n"
        "  ]\n"
        "}\n"
    )
    assert written == expected
    assert json.loads(written) == sample


def test_write_manifest_overwrites(tmp_path: Path) -> None:
    first = {
        "source": {"path": "a", "sha256": "x"},
        "grid": {"rows": 1, "cols": 1},
        "labels": "off",
        "keying": "color",
        "cells": [],
    }
    second = {
        "source": {"path": "b", "sha256": "y"},
        "grid": {"rows": 2, "cols": 2},
        "labels": "off",
        "keying": "alpha",
        "cells": [],
    }
    manifest.write_manifest(first, tmp_path)
    manifest.write_manifest(second, tmp_path)
    written = json.loads((tmp_path / "manifest.json").read_text())
    assert written == second
