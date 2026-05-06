"""Unit tests for alpha masking and keying-mode resolution."""

import numpy as np
import pytest
from PIL import Image

from sprite_unsheet.errors import MaskError
from sprite_unsheet.masking import (
    alpha_passthrough,
    composite_rgba,
    feather_alpha,
    flood_fill_mask,
    resolve_keying_mode,
)


def _rgb_with_square(
    bg: tuple[int, int, int] = (0, 0, 0),
    fg: tuple[int, int, int] = (255, 255, 255),
    size: int = 100,
    square_box: tuple[int, int, int, int] = (30, 30, 70, 70),
) -> np.ndarray:
    arr = np.full((size, size, 3), bg, dtype=np.uint8)
    x0, y0, x1, y1 = square_box
    arr[y0:y1, x0:x1] = fg
    return arr


def _opaque_rgb(width: int = 10, height: int = 10) -> Image.Image:
    return Image.new("RGB", (width, height), color=(0, 0, 0))


def _rgba_uniform_alpha(width: int = 10, height: int = 10, alpha: int = 255) -> Image.Image:
    return Image.new("RGBA", (width, height), color=(0, 0, 0, alpha))


def _rgba_mixed_alpha(width: int = 10, height: int = 10) -> Image.Image:
    arr = np.zeros((height, width, 4), dtype=np.uint8)
    arr[:, : width // 2, 3] = 0
    arr[:, width // 2 :, 3] = 255
    return Image.fromarray(arr, mode="RGBA")


def test_flood_fill_mask_solid_bg_with_square() -> None:
    image = _rgb_with_square()
    mask = flood_fill_mask(image, bg_tolerance=24)

    assert mask.shape == (100, 100)
    assert mask.dtype == np.uint8
    assert mask[0, 0] == 0
    assert mask[0, 99] == 0
    assert mask[99, 0] == 0
    assert mask[99, 99] == 0
    assert (mask[30:70, 30:70] == 255).all()


def test_flood_fill_mask_enclosed_pocket_kept_as_foreground() -> None:
    image = np.full((100, 100, 3), (255, 255, 255), dtype=np.uint8)
    image[:5, :] = (0, 0, 0)
    image[-5:, :] = (0, 0, 0)
    image[:, :5] = (0, 0, 0)
    image[:, -5:] = (0, 0, 0)
    image[35:65, 35:65] = (0, 0, 0)

    mask = flood_fill_mask(image, bg_tolerance=24)

    assert mask[2, 2] == 0
    assert mask[20, 20] == 255
    assert mask[50, 50] == 255


def test_flood_fill_mask_unions_all_four_corners() -> None:
    image = np.full((100, 100, 3), (255, 255, 255), dtype=np.uint8)
    image[:30, :30] = (0, 0, 0)
    image[:30, 70:] = (0, 0, 0)
    image[70:, :30] = (0, 0, 0)
    image[70:, 70:] = (0, 0, 0)

    mask = flood_fill_mask(image, bg_tolerance=24)

    assert mask[5, 5] == 0
    assert mask[5, 95] == 0
    assert mask[95, 5] == 0
    assert mask[95, 95] == 0
    assert mask[50, 50] == 255


def test_flood_fill_mask_tolerance_reaches_off_bg() -> None:
    image = _rgb_with_square(bg=(10, 10, 10), fg=(200, 200, 200))
    mask = flood_fill_mask(image, bg_tolerance=24)

    assert mask[0, 0] == 0
    assert (mask[30:70, 30:70] == 255).all()


def test_flood_fill_mask_rejects_bad_input() -> None:
    with pytest.raises(MaskError):
        flood_fill_mask(np.zeros((10, 10), dtype=np.uint8), bg_tolerance=24)
    with pytest.raises(MaskError):
        flood_fill_mask(np.zeros((10, 10, 3), dtype=np.float32), bg_tolerance=24)
    with pytest.raises(MaskError):
        flood_fill_mask(_rgb_with_square(), bg_tolerance=-1)


def test_feather_alpha_softens_edges() -> None:
    mask = np.zeros((50, 50), dtype=np.uint8)
    mask[:, 25:] = 255

    blurred = feather_alpha(mask, sigma=1.0)

    assert blurred.shape == mask.shape
    assert blurred.dtype == np.uint8
    edge_left = blurred[:, 24]
    edge_right = blurred[:, 25]
    assert ((edge_left > 0) & (edge_left < 255)).all()
    assert ((edge_right > 0) & (edge_right < 255)).all()
    assert (blurred[:, 0] == 0).all()
    assert (blurred[:, 49] == 255).all()


def test_feather_alpha_rejects_bad_input() -> None:
    with pytest.raises(MaskError):
        feather_alpha(np.zeros((10, 10, 3), dtype=np.uint8))
    with pytest.raises(MaskError):
        feather_alpha(np.zeros((10, 10), dtype=np.float32))


def test_alpha_passthrough_byte_equal() -> None:
    gradient = np.tile(np.arange(256, dtype=np.uint8), (10, 1))
    rgba = np.zeros((10, 256, 4), dtype=np.uint8)
    rgba[..., 3] = gradient
    image = Image.fromarray(rgba, mode="RGBA")

    out = alpha_passthrough(image)

    assert out.shape == (10, 256)
    assert out.dtype == np.uint8
    assert np.array_equal(out, gradient)


def test_alpha_passthrough_rejects_non_rgba() -> None:
    with pytest.raises(MaskError):
        alpha_passthrough(_opaque_rgb())


@pytest.mark.parametrize(
    ("image_factory", "requested", "expected"),
    [
        (_opaque_rgb, "auto", "color"),
        (_rgba_uniform_alpha, "auto", "color"),
        (_rgba_mixed_alpha, "auto", "alpha"),
        (_rgba_mixed_alpha, "color", "color"),
        (_rgba_mixed_alpha, "alpha", "alpha"),
        (_opaque_rgb, "color", "color"),
    ],
)
def test_resolve_keying_mode_resolutions(image_factory, requested: str, expected: str) -> None:
    assert resolve_keying_mode(image_factory(), requested) == expected


@pytest.mark.parametrize("image_factory", [_opaque_rgb, _rgba_uniform_alpha])
def test_resolve_keying_mode_explicit_alpha_rejects_opaque(image_factory) -> None:
    with pytest.raises(MaskError):
        resolve_keying_mode(image_factory(), "alpha")


def test_composite_rgba_basic() -> None:
    rgb = np.tile(np.arange(30, dtype=np.uint8).reshape(10, 3), (10, 1, 1))
    mask = np.full((10, 10), 128, dtype=np.uint8)

    out = composite_rgba(rgb, mask)

    assert out.mode == "RGBA"
    assert out.size == (10, 10)
    assert np.array_equal(np.array(out.getchannel("A")), mask)
    assert np.array_equal(np.array(out.convert("RGB")), rgb)


def test_composite_rgba_rejects_shape_mismatch() -> None:
    rgb = np.zeros((10, 10, 3), dtype=np.uint8)
    bad_mask = np.zeros((10, 5), dtype=np.uint8)
    with pytest.raises(MaskError):
        composite_rgba(rgb, bad_mask)
