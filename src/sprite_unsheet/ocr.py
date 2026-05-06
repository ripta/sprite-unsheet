"""Tesseract invocation, label sanitization, confidence handling."""

import re
from collections.abc import Iterable
from typing import Literal

import pytesseract
from PIL import Image

from .errors import OCRError

LabelsMode = Literal["auto", "on", "off"]
ResolvedLabelsMode = Literal["on", "off"]

_SLUG_RE = re.compile(r"[a-z0-9]+")


def run_ocr(label_band: Image.Image) -> tuple[str, int]:
    """Run Tesseract on a label band and return its raw text and confidence.

    Calls `pytesseract.image_to_data` with `--psm 7` (single text line)
    and aggregates word-level entries: `raw_text` is the space-joined
    non-empty word tokens, and `confidence` is the maximum non-negative
    word confidence reported by Tesseract. Returns `("", 0)` when the
    band yields no positive-confidence tokens. Raises `OCRError` when
    the system Tesseract binary is missing or returns an error.
    """
    try:
        data = pytesseract.image_to_data(
            label_band,
            config="--psm 7",
            output_type=pytesseract.Output.DICT,
        )
    except pytesseract.TesseractNotFoundError as err:
        raise OCRError(
            "tesseract binary not found on PATH; install via `brew install tesseract`"
        ) from err
    except pytesseract.TesseractError as err:
        raise OCRError(f"tesseract failed: {err}") from err

    words: list[str] = []
    best_conf = -1
    for raw_conf, raw_text in zip(data["conf"], data["text"], strict=True):
        conf = int(float(raw_conf))
        if conf < 0:
            continue
        token = raw_text.strip() if raw_text else ""
        if token:
            words.append(token)
        if conf > best_conf:
            best_conf = conf

    if best_conf < 0:
        return "", 0
    return " ".join(words), best_conf


def sanitize_label(raw_text: str) -> str | None:
    """Lowercase and strip to `[a-z0-9]+`, joining matches with no separator.

    Returns `None` when the input contains no alphanumeric characters
    (empty string, punctuation-only, whitespace-only).
    """
    matches = _SLUG_RE.findall(raw_text.lower())
    if not matches:
        return None
    return "".join(matches)


def resolve_labels_mode(
    cells_with_label_band: Iterable[tuple[int, int, Image.Image]],
    requested: LabelsMode,
    min_confidence: int,
) -> tuple[ResolvedLabelsMode, dict[tuple[int, int], tuple[str, int]] | None]:
    """Resolve a labels mode against per-cell OCR output.

    `"on"` and `"off"` short-circuit without iterating; the per-cell
    OCR pass runs in the main pipeline. `"auto"` OCRs every input cell
    once, builds a `(row, col) → (raw_text, confidence)` cache, and
    resolves to `"on"` with the cache when any cell crosses
    `min_confidence`. Otherwise it resolves to `"off"` and discards
    the cache.
    """
    if requested == "on":
        return "on", None
    if requested == "off":
        return "off", None
    if requested != "auto":
        raise OCRError(f"unknown labels mode: {requested!r}")

    cache: dict[tuple[int, int], tuple[str, int]] = {}
    any_above = False
    for row, col, band in cells_with_label_band:
        text, conf = run_ocr(band)
        cache[(row, col)] = (text, conf)
        if conf >= min_confidence:
            any_above = True

    if any_above:
        return "on", cache
    return "off", None
