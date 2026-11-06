"""Tests for blending in the working model."""

from fractions import Fraction

import pytest

from led_zone_notation.colors.blend import blend
from led_zone_notation.colors.types import HSBK, RGBf, Special

H = Fraction(1, 2)


def test_hsbk_reference_behavior() -> None:
    result = blend(HSBK(350, 100, 100, 3500), HSBK(10, 100, 100, 3500), H)
    assert isinstance(result, HSBK)
    assert result.hue == 0
    assert blend(HSBK(240, 100, 100, 3500), HSBK(0, 0, 100, 6500), H) == HSBK(
        240, 50, 100, 5000
    )
    # Half to even: 3500.5 rounds to 3500, 3501.5 rounds to 3502.
    mid = blend(HSBK(0, 100, 100, 3500), HSBK(0, 100, 100, 3501), H)
    assert isinstance(mid, HSBK)
    assert mid.kelvin == 3500
    odd = blend(HSBK(0, 100, 100, 3501), HSBK(0, 100, 100, 3502), H)
    assert isinstance(odd, HSBK)
    assert odd.kelvin == 3502


def test_hue_stays_below_360() -> None:
    result = blend(HSBK(10, 100, 100, 3500), HSBK(350, 100, 100, 3500), H)
    assert isinstance(result, HSBK)
    assert result.hue == 0
    start = blend(HSBK(350, 100, 100, 3500), HSBK(10, 100, 100, 3500), Fraction(0))
    assert isinstance(start, HSBK)
    assert start.hue == 350


def test_white_start_takes_other_hue() -> None:
    assert blend(HSBK(0, 0, 100, 6500), HSBK(120, 100, 100, 3500), H) == HSBK(
        120, 50, 100, 5000
    )


def test_two_white_ends_swap_hues() -> None:
    # SPEC.md 8.3: each white end takes the other end's hue, so a blend of two
    # whites starts at B's hue and ends at A's, the short way round.
    a, b = HSBK(10, 0, 100, 3500), HSBK(200, 0, 50, 6500)
    assert blend(a, b, Fraction(0)) == HSBK(200, 0, 100, 3500)
    assert blend(a, b, H) == HSBK(285, 0, 75, 5000)
    assert blend(a, b, Fraction(1)) == HSBK(10, 0, 50, 6500)


def test_turn_off_only_dims() -> None:
    assert blend(HSBK(0, 100, 100, 3500), Special.TURN_OFF, H) == HSBK(0, 100, 50, 3500)
    assert blend(Special.TURN_OFF, HSBK(120, 80, 60, 2700), Fraction(1, 4)) == HSBK(
        120, 80, 15, 2700
    )
    assert blend(Special.TURN_OFF, Special.TURN_OFF, H) is Special.TURN_OFF


def test_explicit_dark_end_blends_normally() -> None:
    assert blend(HSBK(0, 100, 100, 3500), HSBK(240, 100, 0, 3500), H) == HSBK(
        300, 100, 50, 3500
    )


def test_rgb_linear() -> None:
    assert blend(RGBf(255, 0, 0), RGBf(0, 0, 255), H) == RGBf(127.5, 0, 127.5)
    assert blend(RGBf(200, 100, 0), Special.TURN_OFF, Fraction(1, 4)) == RGBf(
        150, 75, 0
    )
    assert blend(Special.TURN_OFF, RGBf(200, 100, 0), Fraction(1, 4)) == RGBf(50, 25, 0)


def test_mixed_models_are_rejected() -> None:
    with pytest.raises(TypeError):
        blend(HSBK(0, 0, 0, 3500), RGBf(0, 0, 0), H)
    with pytest.raises(TypeError):
        blend(RGBf(0, 0, 0), HSBK(0, 0, 0, 3500), H)
    with pytest.raises(TypeError):
        blend(Special.USE_CURRENT, Special.TURN_OFF, H)


def test_hue_never_rounds_up_to_360() -> None:
    t = Fraction(1, 2) - Fraction(1, 10**20)
    result = blend(HSBK(350, 100, 100, 3500), HSBK(10, 100, 100, 3500), t)
    assert isinstance(result, HSBK)
    assert 0 <= result.hue < 360
