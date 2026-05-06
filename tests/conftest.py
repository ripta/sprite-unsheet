"""Shared pytest fixtures for sprite-unsheet tests."""

import pytesseract
import pytest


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
