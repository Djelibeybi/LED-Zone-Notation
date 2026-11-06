"""Blending in the working model (SPEC section 8.3)."""

from fractions import Fraction

from led_zone_notation.colors.types import (
    HSBK,
    TURN_OFF_RGBF,
    RGBf,
    Special,
    WorkingColor,
)


def _dim(color: HSBK, factor: Fraction) -> HSBK:
    """Scale the brightness of `color` by `factor`, as `turn_off` blends do."""
    return HSBK(
        color.hue,
        color.saturation,
        float(Fraction(color.brightness) * factor),
        color.kelvin,
    )


def _blend_hsbk(a: HSBK, b: HSBK, t: Fraction) -> HSBK:
    start_hue = Fraction(b.hue if a.saturation == 0 else a.hue)
    end_hue = Fraction(a.hue if b.saturation == 0 else b.hue)
    delta = ((end_hue - start_hue + 180) % 360) - 180
    sat_a, sat_b = Fraction(a.saturation), Fraction(b.saturation)
    bri_a, bri_b = Fraction(a.brightness), Fraction(b.brightness)
    hue = float((start_hue + delta * t) % 360)
    if hue >= 360:  # float() can round a value just below 360 up to 360.0
        hue = 0.0
    return HSBK(
        hue,
        float(sat_a + (sat_b - sat_a) * t),
        float(bri_a + (bri_b - bri_a) * t),
        round(a.kelvin + (b.kelvin - a.kelvin) * t),
    )


def _lerp(a: float, b: float, t: Fraction) -> float:
    exact = Fraction(a)
    return float(exact + (Fraction(b) - exact) * t)


def blend(
    a: WorkingColor | Special, b: WorkingColor | Special, t: Fraction
) -> WorkingColor | Special:
    """Blend from `a` to `b` at position `t` in the working model.

    `Special.TURN_OFF` against an HSBK color only dims it; it is returned
    only when both ends are `TURN_OFF`. Against RGB it is (0, 0, 0).
    Mixed models, and `Special.USE_CURRENT`, raise `TypeError`.
    """
    if a is Special.TURN_OFF and b is Special.TURN_OFF:
        return Special.TURN_OFF
    if isinstance(b, HSBK) and a is Special.TURN_OFF:
        return _dim(b, t)
    if isinstance(a, HSBK) and b is Special.TURN_OFF:
        return _dim(a, 1 - t)
    if isinstance(b, RGBf) and a is Special.TURN_OFF:
        a = TURN_OFF_RGBF
    elif isinstance(a, RGBf) and b is Special.TURN_OFF:
        b = TURN_OFF_RGBF
    if isinstance(a, HSBK) and isinstance(b, HSBK):
        return _blend_hsbk(a, b, t)
    if isinstance(a, RGBf) and isinstance(b, RGBf):
        return RGBf(
            _lerp(a.red, b.red, t),
            _lerp(a.green, b.green, t),
            _lerp(a.blue, b.blue, t),
        )
    msg = f"cannot blend {a!r} with {b!r}"
    raise TypeError(msg)
