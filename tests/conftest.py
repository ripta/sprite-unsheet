"""Shared pytest fixtures for sprite-unsheet tests."""

import pytesseract
import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--update-golden",
        action="store_true",
        default=False,
        help="Regenerate golden files instead of asserting against them.",
    )


@pytest.fixture(scope="session")
def update_golden(request: pytest.FixtureRequest) -> bool:
    """Whether the current run should regenerate goldens."""
    return bool(request.config.getoption("--update-golden"))


@pytest.fixture(scope="session")
def tesseract_available() -> bool:
    """Probe for a working system Tesseract binary."""
    try:
        pytesseract.get_tesseract_version()
    except Exception:
        return False
    return True


@pytest.fixture
def require_tesseract(tesseract_available: bool) -> None:
    """Skip the calling test when no Tesseract binary is on PATH."""
    if not tesseract_available:
        pytest.skip("system tesseract binary not found")
