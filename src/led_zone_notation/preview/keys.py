"""Palette keys for previews: a color's initial, then the first free key."""

import colorsys
from collections.abc import Sequence
from typing import Final

from led_zone_notation.colors.convert import hsbk_to_rgbf
from led_zone_notation.colors.types import HSBK, WorkingColor

# Every key a preview may use, in fallback order. None of them is an operator.
KEYS: Final[str] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"

_BLACK_BELOW = 0.05 * 255  # largest channel
_WHITE_BELOW = 0.20  # HSV saturation
# The upper end of each hue band, in degrees. Red wraps round from 345.
_HUE_BANDS: Final = (
    (15, "R"),
    (45, "O"),
    (75, "Y"),
    (165, "G"),
    (195, "C"),
    (255, "B"),
    (285, "P"),
    (345, "M"),
)


def color_initial(c: WorkingColor, rgb_white_kelvin: int) -> str:
    """Return the uppercase initial of a color's name.

    `K` for black (the largest channel under 5% of 255), `W` for white (HSV
    saturation under 20%), and otherwise the hue band: `R` red, `O` orange,
    `Y` yellow, `G` green, `C` cyan, `B` blue, `P` purple or `M` magenta.
    """
    rgb = hsbk_to_rgbf(c, rgb_white_kelvin) if isinstance(c, HSBK) else c
    top = max(rgb.red, rgb.green, rgb.blue)
    if top < _BLACK_BELOW:
        return "K"
    # On the 0-255 channels, so that 51/255 is exactly 0.2 and isn't white.
    saturation = (top - min(rgb.red, rgb.green, rgb.blue)) / top
    if saturation < _WHITE_BELOW:
        return "W"
    hue, _, _ = colorsys.rgb_to_hsv(rgb.red / 255, rgb.green / 255, rgb.blue / 255)
    degrees = hue * 360
    return next((key for end, key in _HUE_BANDS if degrees < end), "R")


def assign_keys(initials: Sequence[str]) -> list[str]:
    """Give each color, in order of first appearance, a unique key.

    A color takes its uppercase initial, or else its lowercase initial, or
    else the first free key in `A`-`Z`, `a`-`z`, `0`-`9`.

    Args:
        initials: One uppercase initial per color, at most 62.
    """
    taken: set[str] = set()
    keys: list[str] = []
    for initial in initials:
        options = (initial.upper(), initial.lower(), *KEYS)
        key = next(k for k in options if k not in taken)
        taken.add(key)
        keys.append(key)
    return keys
