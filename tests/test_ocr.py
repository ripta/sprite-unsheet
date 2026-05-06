"""Unit tests for OCR invocation, label sanitization, and labels-mode resolution."""

from collections.abc import Iterator

import pytesseract
import pytest
from PIL import Image, ImageDraw, ImageFont

from sprite_unsheet import ocr
from sprite_unsheet.errors import OCRError
from sprite_unsheet.ocr import resolve_labels_mode, run_ocr, sanitize_label


def _blank_band(width: int = 60, height: int = 20) -> Image.Image:
    return Image.new("L", (width, height), color=255)


def _rendered_text_band(
    text: str, width: int = 240, height: int = 64, font_size: int = 40
) -> Image.Image:
    image = Image.new("L", (width, height), color=255)
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=font_size)
    draw.text((10, 5), text, fill=0, font=font)
    return image


def _exploding_cells() -> Iterator[tuple[int, int, Image.Image]]:
    raise AssertionError("resolve_labels_mode must not iterate on explicit on/off")
    yield  # pragma: no cover — marks this as a generator


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", None),
        ("   ", None),
        ("!!! ??? ...", None),
        ("Hello", "hello"),
        ("HOT", "hot"),
        ("MIND BLOWN", "mindblown"),
        ("happy face", "happyface"),
        ("Foo123 bar456", "foo123bar456"),
        ("café 1", "caf1"),
    ],
)
def test_sanitize_label(raw: str, expected: str | None) -> None:
    assert sanitize_label(raw) == expected


def test_resolve_labels_mode_on_short_circuits() -> None:
    mode, cache = resolve_labels_mode(_exploding_cells(), "on", min_confidence=60)
    assert mode == "on"
    assert cache is None


def test_resolve_labels_mode_off_short_circuits() -> None:
    mode, cache = resolve_labels_mode(_exploding_cells(), "off", min_confidence=60)
    assert mode == "off"
    assert cache is None


def test_resolve_labels_mode_auto_all_below_threshold(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted = iter([("noise", 10), ("garbage", 20), ("", 0)])
    monkeypatch.setattr(ocr, "run_ocr", lambda _band: next(scripted))

    cells = [(0, 0, _blank_band()), (0, 1, _blank_band()), (1, 0, _blank_band())]
    mode, cache = resolve_labels_mode(cells, "auto", min_confidence=60)

    assert mode == "off"
    assert cache is None


def test_resolve_labels_mode_auto_one_above_threshold(monkeypatch: pytest.MonkeyPatch) -> None:
    scripted = iter([("noise", 10), ("HAPPY", 92), ("", 0)])
    monkeypatch.setattr(ocr, "run_ocr", lambda _band: next(scripted))

    cells = [(0, 0, _blank_band()), (0, 1, _blank_band()), (1, 0, _blank_band())]
    mode, cache = resolve_labels_mode(cells, "auto", min_confidence=60)

    assert mode == "on"
    assert cache == {
        (0, 0): ("noise", 10),
        (0, 1): ("HAPPY", 92),
        (1, 0): ("", 0),
    }


def test_resolve_labels_mode_rejects_unknown_mode() -> None:
    with pytest.raises(OCRError):
        resolve_labels_mode([], "sometimes", min_confidence=60)  # type: ignore[arg-type]


def test_run_ocr_raises_when_binary_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    def _raise(*_args: object, **_kwargs: object) -> None:
        raise pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(pytesseract, "image_to_data", _raise)

    with pytest.raises(OCRError):
        run_ocr(_blank_band())


def test_run_ocr_reads_rendered_text(require_tesseract: None) -> None:
    image = _rendered_text_band("HELLO")
    text, conf = run_ocr(image)

    assert isinstance(text, str)
    assert isinstance(conf, int)
    assert conf > 0
    assert sanitize_label(text) is not None


def test_run_ocr_blank_image_returns_zero_confidence(require_tesseract: None) -> None:
    _text, conf = run_ocr(_blank_band(width=100, height=30))

    assert conf == 0
