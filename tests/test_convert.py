"""Tests for color classes and conversions."""

import math

import pytest

from led_zone_notation import HSBK, RGB, XY
from led_zone_notation.colors.convert import (
    delta_e_2000,
    hsbk_to_rgbf,
    kelvin_white,
    rgbf_to_hsbk,
    rgbf_to_lab,
    rgbf_to_rgb,
    rgbf_to_xy,
    to_lab,
    xy_to_rgbf,
)
from led_zone_notation.colors.types import RGBf, Special

W = 6500


def test_kelvin_white_neutral_and_warm() -> None:
    assert kelvin_white(6500, W) == (1.0, 1.0, 1.0)
    r, g, b = kelvin_white(2700, W)
    assert r == 1.0 and 0 < b < g < 1.0
    assert kelvin_white(4000, W)[2] > kelvin_white(2700, W)[2]  # cooler means bluer
    assert max(kelvin_white(10000, W)) == 1.0 and max(kelvin_white(1000, W)) == 1.0


def test_hsbk_to_rgb_is_hsv_for_saturated_colors() -> None:
    assert rgbf_to_rgb(hsbk_to_rgbf(HSBK(0, 100, 100, 3500), W)) == RGB(255, 0, 0)
    # 127.5 rounds half to even
    assert rgbf_to_rgb(hsbk_to_rgbf(HSBK(240, 100, 50, 3500), W)) == RGB(0, 0, 128)
    assert rgbf_to_rgb(hsbk_to_rgbf(HSBK(0, 0, 100, 6500), W)) == RGB(255, 255, 255)


@pytest.mark.parametrize(
    ("hue", "expected"),
    [
        (0, (255, 0, 0)),
        (60, (255, 255, 0)),
        (120, (0, 255, 0)),
        (180, (0, 255, 255)),
        (240, (0, 0, 255)),
        (300, (255, 0, 255)),
        (360, (255, 0, 0)),
    ],
)
def test_hue_sectors(hue: float, expected: tuple[int, int, int]) -> None:
    got = rgbf_to_rgb(hsbk_to_rgbf(HSBK(hue, 100, 100, 3500), W))
    assert got == RGB(*expected)


def test_rgb_to_hsbk_uses_rgb_white_kelvin() -> None:
    assert rgbf_to_hsbk(RGBf(255, 0, 0), W) == HSBK(0.0, 100.0, 100.0, 6500)
    assert rgbf_to_hsbk(RGBf(255, 255, 255), W) == HSBK(0.0, 0.0, 100.0, 6500)
    assert rgbf_to_hsbk(RGBf(0, 0, 0), 5000) == HSBK(0.0, 0.0, 0.0, 5000)


def test_xy_matches_home_assistant_at_full_brightness() -> None:
    for xy, expected in [
        ((0.35, 0.35), (255, 243, 222)),
        ((1, 0), (255, 0, 60)),
        ((0, 1), (0, 255, 0)),
        ((0, 0), (0, 63, 255)),
    ]:
        got = xy_to_rgbf(*xy)
        assert all(
            abs(a - b) <= 1 for a, b in zip((got.red, got.green, got.blue), expected)
        )


def test_xy_never_exceeds_255() -> None:
    got = xy_to_rgbf(0.3127, 0.3290)
    assert max(got.red, got.green, got.blue) == pytest.approx(255)


def test_lab_of_very_dark_color_uses_linear_segment() -> None:
    lab = rgbf_to_lab(RGBf(1, 1, 1))
    assert 0 < lab[0] < 1
    assert rgbf_to_lab(RGBf(0, 0, 0)) == pytest.approx((0.0, 0.0, 0.0), abs=1e-9)


def test_rgb_to_xy() -> None:
    red = rgbf_to_xy(RGBf(255, 0, 0))
    assert abs(red.x - 0.701) < 0.0005 and abs(red.y - 0.299) < 0.0005
    assert red.brightness == 100.0
    assert rgbf_to_xy(RGBf(0, 0, 0)) == XY(0.3127, 0.3290, 0.0)
    assert rgbf_to_xy(RGBf(128, 0, 0)).brightness == pytest.approx(128 / 255 * 100)


def test_lab_and_ciede2000_reference_values() -> None:
    assert rgbf_to_lab(RGBf(255, 0, 0)) == pytest.approx(
        (53.2408, 80.0925, 67.2032), abs=0.01
    )
    assert delta_e_2000((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485)) == (
        pytest.approx(2.0425, abs=1e-4)
    )
    assert delta_e_2000((50.0, 2.5, 0.0), (73.0, 25.0, -18.0)) == pytest.approx(
        27.1492, abs=1e-4
    )


@pytest.mark.parametrize(
    ("lab1", "lab2", "expected"),
    [
        # Sharma, Wu and Dalal (2005) test pairs covering the hue branches.
        ((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485), 2.0425),
        ((50.0, 3.1571, -77.2803), (50.0, 0.0, -82.7485), 2.8615),
        ((50.0, 2.8361, -74.0200), (50.0, 0.0, -82.7485), 3.4412),
        ((50.0, -1.3802, -84.2814), (50.0, 0.0, -82.7485), 1.0000),
        ((50.0, 0.0, 0.0), (50.0, -1.0, 2.0), 2.3669),
        ((50.0, 2.49, -0.001), (50.0, -2.49, 0.0009), 7.1792),
        ((50.0, 2.49, -0.001), (50.0, -2.49, 0.0011), 7.2195),
        ((50.0, 2.5, 0.0), (50.0, 0.0, -2.5), 4.3065),
        ((50.0, 2.5, 0.0), (73.0, 25.0, -18.0), 27.1492),
        ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
        ((22.7233, 20.0904, -46.694), (23.0331, 14.973, -42.5619), 2.0373),
        ((2.0776, 0.0795, -1.135), (0.9033, -0.0636, -0.5514), 0.9082),
        ((50.0, 0.0, 0.0), (50.0, 0.0, 0.0), 0.0),
    ],
)
def test_ciede2000_sharma_pairs(
    lab1: tuple[float, float, float],
    lab2: tuple[float, float, float],
    expected: float,
) -> None:
    assert delta_e_2000(lab1, lab2) == pytest.approx(expected, abs=1e-4)


def test_to_lab_accepts_hsbk_and_rgbf() -> None:
    red = RGBf(255, 0, 0)
    assert to_lab(red, W) == rgbf_to_lab(red)
    assert to_lab(HSBK(0, 100, 100, 3500), W) == pytest.approx(
        rgbf_to_lab(red), abs=1e-9
    )


def test_types() -> None:
    assert HSBK(1.0, 2.0, 3.0, 4000).to_dict() == {
        "hue": 1.0,
        "saturation": 2.0,
        "brightness": 3.0,
        "kelvin": 4000,
    }
    assert RGB(255, 0, 16).to_list() == [255, 0, 16]
    assert RGB(255, 0, 16).to_hex() == "#ff0010"
    assert XY(0.1, 0.2, 50.0).to_dict() == {"x": 0.1, "y": 0.2, "brightness": 50.0}
    assert Special.TURN_OFF.value == "turn_off"
    assert Special.USE_CURRENT.value == "use_current"


@pytest.mark.parametrize("hue", [-1e-20, math.nextafter(360, 0), 360.0, -360.0])
def test_hue_sector_index_never_overflows(hue: float) -> None:
    result = hsbk_to_rgbf(HSBK(hue, 100, 100, W), W)
    assert result.red == pytest.approx(255)
    assert result.green == pytest.approx(0, abs=1e-6)
