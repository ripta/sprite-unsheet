"""Alpha masking: corner flood-fill, alpha pass-through, edge feathering."""

from typing import Literal

import cv2
import numpy as np
from PIL import Image

from .errors import MaskError

KeyingMode = Literal["auto", "color", "alpha"]
ResolvedKeyingMode = Literal["color", "alpha"]


def resolve_keying_mode(image: Image.Image, requested: KeyingMode) -> ResolvedKeyingMode:
    """Resolve a keying mode against the input image.

    `auto` inspects the alpha channel: non-uniform alpha resolves to
    `"alpha"`; opaque RGB or RGBA-with-uniform-alpha resolves to `"color"`.
    `"color"` returns `"color"` regardless of input. `"alpha"` returns
    `"alpha"` but raises `MaskError` if the input lacks a non-uniform
    alpha channel.
    """
    if requested == "color":
        return "color"

    has_non_uniform_alpha = _has_non_uniform_alpha(image)

    if requested == "alpha":
        if not has_non_uniform_alpha:
            raise MaskError(
                "explicit --keying=alpha requires non-uniform alpha; "
                f"input mode={image.mode} has no translucent pixels"
            )
        return "alpha"

    if requested == "auto":
        return "alpha" if has_non_uniform_alpha else "color"

    raise MaskError(f"unknown keying mode: {requested!r}")


def flood_fill_mask(image: np.ndarray, bg_tolerance: int) -> np.ndarray:
    """Build a foreground mask via 8-connectivity corner flood-fill in Lab.

    Converts the input HxWx3 uint8 RGB array to CIE Lab (8-bit), runs
    `cv2.floodFill` from each of the four corners with `loDiff` and
    `upDiff` set to `(bg_tolerance,) * 3`, unions the four background
    masks, and inverts to a foreground mask. Returns a HxW uint8 array
    with values 0 (background) and 255 (foreground).
    """
    if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
        raise MaskError(
            f"flood_fill_mask requires HxWx3 uint8 RGB input; "
            f"got shape={image.shape} dtype={image.dtype}"
        )
    if bg_tolerance < 0:
        raise MaskError(f"bg_tolerance must be >= 0, got {bg_tolerance}")

    lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
    height, width = lab.shape[:2]
    diff = (int(bg_tolerance),) * 3
    flags = 8 | (255 << 8) | cv2.FLOODFILL_MASK_ONLY
    seeds = ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1))

    bg = np.zeros((height, width), dtype=np.uint8)
    for seed in seeds:
        lab_copy = lab.copy()
        mask_buf = np.zeros((height + 2, width + 2), dtype=np.uint8)
        cv2.floodFill(lab_copy, mask_buf, seed, 0, diff, diff, flags)
        bg = np.maximum(bg, mask_buf[1:-1, 1:-1])

    return 255 - bg


def feather_alpha(mask: np.ndarray, sigma: float = 1.0) -> np.ndarray:
    """Apply a Gaussian blur to soften alpha edges.

    HxW uint8 in {0, 255} → HxW uint8 in [0, 255]. Used only on
    color-keyed cells; alpha pass-through inputs are not feathered.
    """
    if mask.ndim != 2 or mask.dtype != np.uint8:
        raise MaskError(
            f"feather_alpha requires HxW uint8 input; got shape={mask.shape} dtype={mask.dtype}"
        )
    return cv2.GaussianBlur(mask, (0, 0), sigmaX=sigma, sigmaY=sigma)


def alpha_passthrough(rgba_image: Image.Image) -> np.ndarray:
    """Return the input image's alpha channel as a HxW uint8 array.

    Raises `MaskError` if the input is not RGBA. Returned bytes are
    byte-equal to the input alpha channel.
    """
    if rgba_image.mode != "RGBA":
        raise MaskError(f"alpha_passthrough requires an RGBA image; got mode={rgba_image.mode!r}")
    return np.array(rgba_image.getchannel("A"), dtype=np.uint8)


def composite_rgba(glyph_rgb: np.ndarray, mask: np.ndarray) -> Image.Image:
    """Stack RGB and a single-channel mask into an RGBA PIL image.

    `glyph_rgb` is HxWx3 uint8; `mask` is HxW uint8. Caller decides
    whether to feather the mask first (color keying) or pass alpha
    through (alpha keying); this function only stacks.
    """
    if glyph_rgb.ndim != 3 or glyph_rgb.shape[2] != 3 or glyph_rgb.dtype != np.uint8:
        raise MaskError(
            f"composite_rgba requires HxWx3 uint8 RGB; "
            f"got shape={glyph_rgb.shape} dtype={glyph_rgb.dtype}"
        )
    if mask.ndim != 2 or mask.dtype != np.uint8:
        raise MaskError(
            f"composite_rgba requires HxW uint8 mask; got shape={mask.shape} dtype={mask.dtype}"
        )
    if mask.shape != glyph_rgb.shape[:2]:
        raise MaskError(f"mask shape {mask.shape} does not match RGB shape {glyph_rgb.shape[:2]}")

    rgba = np.dstack([glyph_rgb, mask])
    return Image.fromarray(rgba, mode="RGBA")


def _has_non_uniform_alpha(image: Image.Image) -> bool:
    if image.mode != "RGBA":
        return False
    alpha = np.asarray(image.getchannel("A"), dtype=np.uint8)
    return bool(alpha.min() < 255)
