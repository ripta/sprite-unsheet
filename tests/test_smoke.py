"""Smoke test: --help renders and lists every flag."""

from typer.testing import CliRunner

from sprite_unsheet.cli import app

runner = CliRunner()


def test_help_exits_zero() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for flag in (
        "--rows",
        "--cols",
        "--out",
        "--labels",
        "--keying",
        "--label-fraction",
        "--bg-tolerance",
        "--margin",
        "--ocr-min-confidence",
        "--dump-cells",
        "--dump-masks",
        "--dump-labels",
    ):
        assert flag in result.stdout, f"missing flag in --help: {flag}"
