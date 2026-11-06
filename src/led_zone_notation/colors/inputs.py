"""Parse every supported color input form into a working color."""

import math
import re
import string
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Literal, cast

from led_zone_notation.colors.convert import (
    hsbk_to_rgbf,
    kelvin_white,
    rgbf_to_hsbk,
    xy_to_rgbf,
)
from led_zone_notation.colors.css import NAMED_COLORS
from led_zone_notation.colors.types import HSBK, RGBf, Special, WorkingColor
from led_zone_notation.errors import ColorError, shown

_HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")
# A number in rgb() and hsl(): ASCII digits only, with an optional sign and
# decimal point. No exponent, no underscores.
_NUMBER = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)")
_SPACE = " \t\n\r\f"  # the ASCII whitespace allowed inside a color function
_SPLIT = re.compile(f"[{_SPACE}]+")
# Lowercase ASCII letters only, so that, say, the kelvin sign (U+212A) doesn't
# fold to `k` the way `str.lower` folds it.
_ASCII_LOWER = str.maketrans(string.ascii_uppercase, string.ascii_lowercase)

_DEFAULT_KELVIN = 3500
KELVIN_MIN = 1000  # the kelvin range of colors and model options
KELVIN_MAX = 10000


@dataclass(frozen=True, slots=True)
class ColorOptions:
    """Model options that decide how white and RGB-space colors convert.

    Immutable. A `ZoneNotation` checks its options and keeps them here, as
    `ZoneNotation.options`, and every `Pattern` it parses carries them.

    Attributes:
        rgb_white_kelvin: The kelvin that RGB white (255, 255, 255) stands for.
        white_kelvin: The kelvin of the `white` channel of RGBW colors.
        cold_white_kelvin: The kelvin of the `cold_white` channel of RGBWW.
        warm_white_kelvin: The kelvin of the `warm_white` channel of RGBWW.
    """

    rgb_white_kelvin: int = 6500
    white_kelvin: int = 4000
    cold_white_kelvin: int = 6500
    warm_white_kelvin: int = 2700


@dataclass(frozen=True, slots=True)
class _Where:
    """Where the color being parsed sits, for error locations."""

    field: str
    key: str | None
    index: int | None

    def error(self, code: str, message: str, **placeholders: object) -> ColorError:
        return ColorError(
            code,
            message,
            field=self.field,
            key=self.key,
            column=self.index,
            placeholders=placeholders,
        )

    def invalid(self, value: object, component: str, message: str) -> ColorError:
        return self.error("invalid_color", message, value=value, component=component)


def _number(
    value: object,
    where: _Where,
    component: str,
    low: float,
    high: float,
    *,
    whole: bool = False,
) -> float:
    """Check that `value` is a number in `low`-`high`, and return it as a float.

    Booleans and strings are `invalid_color`, as is a fractional number where a
    whole number is required. NaN, infinity and out-of-range values are
    `out_of_range`.
    """
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise where.invalid(value, component, f"{component} must be a number.")
    try:
        number = float(value)
    except OverflowError:  # an integer beyond the range of a float
        number = math.inf
    if math.isnan(number) or not low <= number <= high:
        raise where.error(
            "out_of_range",
            f"{component} must be from {low:g} to {high:g}.",
            component=component,
            value=value,
            min=f"{low:g}",
            max=f"{high:g}",
        )
    if whole and not number.is_integer():
        raise where.invalid(value, component, f"{component} must be a whole number.")
    return number


def _kelvin(value: object, where: _Where, component: str) -> int:
    return int(_number(value, where, component, KELVIN_MIN, KELVIN_MAX, whole=True))


def _channel(value: object, where: _Where, component: str) -> float:
    return _number(value, where, component, 0, 255, whole=True)


def _percent(value: object, where: _Where, component: str) -> float:
    return _number(value, where, component, 0, 100)


# --- strings ---------------------------------------------------------------


def _hex_color(text: str) -> RGBf:
    digits = text[1:]
    if len(digits) == 3:
        digits = "".join(d * 2 for d in digits)
    return RGBf(*(float(int(digits[i : i + 2], 16)) for i in (0, 2, 4)))


def _function_args(text: str, where: _Where) -> list[str]:
    """Split the arguments of `name(...)`, with or without commas."""
    if not text.endswith(")"):
        raise where.invalid(text, "", "The color function is not closed.")
    body = text[text.index("(") + 1 : -1].strip(_SPACE)
    parts = (
        [part.strip(_SPACE) for part in body.split(",")]
        if "," in body
        else _SPLIT.split(body)
    )
    if len(parts) != 3 or not all(
        _NUMBER.fullmatch(p.removesuffix("%")) for p in parts
    ):
        raise where.invalid(text, "", "The color function needs three numbers.")
    return parts


def _rgb_function(text: str, where: _Where) -> RGBf:
    parts = _function_args(text, where)
    if any(p.endswith("%") for p in parts):
        raise where.invalid(text, "", "rgb() takes numbers, not percentages.")
    red, green, blue = (
        _channel(float(p), where, name)
        for p, name in zip(parts, ("red", "green", "blue"), strict=True)
    )
    return RGBf(red, green, blue)


def _hsl_function(text: str, where: _Where) -> RGBf:
    parts = _function_args(text, where)
    if parts[0].endswith("%") or not (
        parts[1].endswith("%") and parts[2].endswith("%")
    ):
        raise where.invalid(text, "", "hsl() takes a hue, then two percentages.")
    hue = _number(float(parts[0]), where, "hue", 0, 360)
    sat = _percent(float(parts[1][:-1]), where, "saturation") / 100
    light = _percent(float(parts[2][:-1]), where, "lightness") / 100
    amount = sat * min(light, 1 - light)

    def channel(n: int) -> float:
        k = (n + hue / 30) % 12
        value = light - amount * max(-1.0, min(k - 3, 9 - k, 1.0))
        return 255 * min(1.0, max(0.0, value))

    return RGBf(channel(0), channel(8), channel(4))


def _parse_string(text: str, where: _Where) -> RGBf | Special:
    if text == "turn_off":
        return Special.TURN_OFF
    if text == "use_current":
        return Special.USE_CURRENT
    if text.startswith("#"):
        if not _HEX.fullmatch(text):
            raise where.invalid(text, "", "A hex color is #rgb or #rrggbb.")
        return _hex_color(text)
    lowered = text.translate(_ASCII_LOWER)
    if lowered.startswith("rgb("):
        return _rgb_function(lowered, where)
    if lowered.startswith("hsl("):
        return _hsl_function(lowered, where)
    named = NAMED_COLORS.get(lowered)
    if named is None:
        raise where.error("unknown_color", f"{shown(text)} is not a color.", value=text)
    return RGBf(*map(float, named))


# --- shared helpers --------------------------------------------------------


def _with_whites(
    rgb: tuple[float, float, float],
    whites: list[tuple[float, int]],
    options: ColorOptions,
) -> RGBf:
    """Add white channels, then scale down if any channel exceeds 255."""
    red, green, blue = rgb
    for value, kelvin in whites:
        wr, wg, wb = kelvin_white(kelvin, options.rgb_white_kelvin)
        red, green, blue = red + wr * value, green + wg * value, blue + wb * value
    top = max(red, green, blue)
    if top > 255:
        factor = 255 / top
        red, green, blue = red * factor, green * factor, blue * factor
    return RGBf(red, green, blue)


def _scaled(color: RGBf, factor: float) -> RGBf:
    return RGBf(color.red * factor, color.green * factor, color.blue * factor)


def _sequence(value: object, where: _Where, key: str, length: int) -> list[object]:
    """Return `value` as a list when it is a list or tuple of `length` items."""
    items = (
        list(cast("tuple[object, ...]", value))
        if isinstance(value, list | tuple)
        else None
    )
    if items is None or len(items) != length:
        raise where.invalid(
            cast(object, value), key, f"{key} must be {length} numbers in an array."
        )
    return items


def _channels(
    values: object, where: _Where, names: tuple[str, ...], key: str
) -> list[float]:
    """Read a list or tuple of whole-number channels named by `names`."""
    items = _sequence(values, where, key, len(names))
    return [_channel(v, where, n) for v, n in zip(items, names, strict=True)]


def _rgb_family(
    values: list[float], white_kelvins: list[int], options: ColorOptions
) -> RGBf:
    red, green, blue, *whites = values
    return _with_whites((red, green, blue), list(zip(whites, white_kelvins)), options)


def _white_kelvins(count: int, options: ColorOptions) -> list[int]:
    if count == 1:
        return [options.white_kelvin]
    return [options.cold_white_kelvin, options.warm_white_kelvin]


# --- lists -----------------------------------------------------------------

_RGB_NAMES = ("red", "green", "blue")
_RGBW_NAMES = (*_RGB_NAMES, "white")
_RGBWW_NAMES = (*_RGB_NAMES, "cold_white", "warm_white")


def _parse_list(
    values: list[object] | tuple[object, ...], where: _Where, options: ColorOptions
) -> RGBf:
    names = {3: _RGB_NAMES, 4: _RGBW_NAMES, 5: _RGBWW_NAMES}.get(len(values))
    if names is None:
        raise where.error(
            "ambiguous_color",
            "An array of 3, 4 or 5 numbers is a color; write other colors as a dict.",
            value=list(values),
        )
    channels = _channels(values, where, names, "array")
    return _rgb_family(channels, _white_kelvins(len(names) - 3, options), options)


# --- dicts -----------------------------------------------------------------

_HA_COLOR_KEYS = frozenset(
    {
        "rgb_color",
        "rgbw_color",
        "rgbww_color",
        "hs_color",
        "xy_color",
        "color_temp_kelvin",
        "color_name",
    }
)
_HA_KEYS = _HA_COLOR_KEYS | {"brightness", "brightness_pct"}

# form name: (allowed keys, required keys)
_FORMS: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "hsbk": (
        frozenset({"hue", "saturation", "brightness", "kelvin"}),
        frozenset(),  # at least one key, which an empty dict already fails
    ),
    "hsv": (
        frozenset({"hue", "saturation", "value"}),
        frozenset({"hue", "saturation", "value"}),
    ),
    "rgb": (frozenset(_RGB_NAMES), frozenset(_RGB_NAMES)),
    "rgbw": (frozenset(_RGBW_NAMES), frozenset(_RGBW_NAMES)),
    "rgbww": (frozenset(_RGBWW_NAMES), frozenset(_RGBWW_NAMES)),
    "cie": (frozenset({"x", "y", "brightness"}), frozenset({"x", "y"})),
    "white": (frozenset({"mireds", "brightness"}), frozenset({"mireds"})),
    "home_assistant": (_HA_KEYS, frozenset()),  # needs one color key: see below
}


def _match_form(keys: set[object], value: object, where: _Where) -> str:
    """Pick the one form whose key set fits `keys`, or raise."""
    if not keys or not all(any(k in a for a, _ in _FORMS.values()) for k in keys):
        raise where.invalid(value, "", "The dict has no keys or an unknown key.")
    fits: list[str] = []
    for name, (allowed, required) in _FORMS.items():
        if name == "home_assistant":
            required = _HA_COLOR_KEYS & keys
            if not required:
                continue
        if keys <= allowed and (name == "hsbk" or required <= keys):
            fits.append(name)
    if fits:
        return fits[0]  # the forms are built so that at most one can fit
    if any(keys <= allowed for allowed, _ in _FORMS.values()):
        raise where.invalid(value, "", "The dict is missing a required key.")
    raise where.error(
        "ambiguous_color", "The dict mixes keys from different forms.", value=value
    )


def _get(
    data: Mapping[object, object],
    name: str,
    default: float,
    check: Callable[[object, _Where, str], float],
    where: _Where,
) -> float:
    return check(data[name], where, name) if name in data else default


def _hsbk_dict(data: Mapping[object, object], where: _Where) -> HSBK:
    hue = _get(data, "hue", 0.0, lambda v, w, n: _number(v, w, n, 0, 360), where)
    sat = _get(data, "saturation", 0.0, _percent, where)
    bright = _get(data, "brightness", 100.0, _percent, where)
    kelvin = (
        _kelvin(data["kelvin"], where, "kelvin")
        if "kelvin" in data
        else _DEFAULT_KELVIN
    )
    return HSBK(hue, sat, bright, kelvin)


def _hsv_dict(
    data: Mapping[object, object], where: _Where, options: ColorOptions
) -> HSBK:
    return HSBK(
        _number(data["hue"], where, "hue", 0, 360),
        _percent(data["saturation"], where, "saturation"),
        _percent(data["value"], where, "value"),
        options.rgb_white_kelvin,
    )


def _cie_dict(data: Mapping[object, object], where: _Where) -> RGBf:
    x = _number(data["x"], where, "x", 0, 1)
    y = _number(data["y"], where, "y", 0, 1)
    brightness = _get(data, "brightness", 100.0, _percent, where)
    return _scaled(xy_to_rgbf(x, y), brightness / 100)


def _white_dict(data: Mapping[object, object], where: _Where) -> HSBK:
    mireds = _number(data["mireds"], where, "mireds", 100, 1000)
    brightness = _get(data, "brightness", 100.0, _percent, where)
    return HSBK(0.0, 0.0, brightness, round(1_000_000 / mireds))


def _home_assistant(
    data: Mapping[object, object], where: _Where, options: ColorOptions
) -> WorkingColor:
    colors = _HA_COLOR_KEYS & set(data)
    if len(colors) > 1 and colors != frozenset({"hs_color", "color_temp_kelvin"}):
        raise where.error(
            "ambiguous_color",
            "A dict holds one color key, other than hs_color with color_temp_kelvin.",
            value=dict(data),
        )
    if "brightness" in data and "brightness_pct" in data:
        raise where.error(
            "conflicting_brightness",
            "Give brightness or brightness_pct, not both.",
        )
    # Values are checked in the SPEC.md 7.3 table order: color keys, brightness.
    if "hs_color" in data or "color_temp_kelvin" in data:
        hue, sat = (
            _channels_hs(data["hs_color"], where) if "hs_color" in data else (0.0, 0.0)
        )
        kelvin = (
            _kelvin(data["color_temp_kelvin"], where, "color_temp_kelvin")
            if "color_temp_kelvin" in data
            else _DEFAULT_KELVIN
        )
        factor = _ha_brightness(data, where)
        return HSBK(hue, sat, 100.0 if factor is None else factor * 100, kelvin)
    color = _ha_rgb(data, where, options)
    factor = _ha_brightness(data, where)
    return color if factor is None else _scaled(color, factor)


def _ha_brightness(data: Mapping[object, object], where: _Where) -> float | None:
    """Return the brightness as a 0-1 fraction, or None when none is given."""
    factor = (
        _number(data["brightness"], where, "brightness", 0, 255) / 255
        if "brightness" in data
        else None
    )
    if "brightness_pct" in data:
        factor = _percent(data["brightness_pct"], where, "brightness_pct") / 100
    return factor


def _channels_hs(value: object, where: _Where) -> tuple[float, float]:
    hue, sat = _sequence(value, where, "hs_color", 2)
    return _number(hue, where, "hue", 0, 360), _percent(sat, where, "saturation")


def _ha_rgb(
    data: Mapping[object, object],
    where: _Where,
    options: ColorOptions,
) -> RGBf:
    if "color_name" in data:
        name = data["color_name"]
        if not isinstance(name, str):
            raise where.invalid(name, "color_name", "color_name must be a string.")
        named = NAMED_COLORS.get(name.translate(_ASCII_LOWER))
        if named is None:
            raise where.error(
                "unknown_color", f"{shown(name)} is not a color.", value=name
            )
        return RGBf(*map(float, named))
    if "xy_color" in data:
        x, y = _sequence(data["xy_color"], where, "xy_color", 2)
        full = xy_to_rgbf(_number(x, where, "x", 0, 1), _number(y, where, "y", 0, 1))
        return full
    key = next(k for k in ("rgb_color", "rgbw_color", "rgbww_color") if k in data)
    names = {"rgb_color": _RGB_NAMES, "rgbw_color": _RGBW_NAMES}.get(key, _RGBWW_NAMES)
    channels = _channels(data[key], where, names, key)
    color = _rgb_family(channels, _white_kelvins(len(names) - 3, options), options)
    return color


def _parse_dict(
    data: Mapping[object, object], where: _Where, options: ColorOptions
) -> WorkingColor:
    form = _match_form(set(data), data, where)
    if form == "hsbk":
        return _hsbk_dict(data, where)
    if form == "hsv":
        return _hsv_dict(data, where, options)
    if form == "cie":
        return _cie_dict(data, where)
    if form == "white":
        return _white_dict(data, where)
    if form == "home_assistant":
        return _home_assistant(data, where, options)
    names = {"rgb": _RGB_NAMES, "rgbw": _RGBW_NAMES}.get(form, _RGBWW_NAMES)
    channels = [_channel(data[n], where, n) for n in names]
    return _rgb_family(channels, _white_kelvins(len(names) - 3, options), options)


# --- entry point -----------------------------------------------------------


def parse_color(
    value: object,
    *,
    working: Literal["hsbk", "rgb"],
    options: ColorOptions,
    field: str,
    key: str | None = None,
    index: int | None = None,
) -> WorkingColor | Special:
    """Parse any supported color input into the `working` model.

    Args:
        value: A string, a list or tuple, or a dict (SPEC.md section 7).
        working: The working model, `hsbk` or `rgb`.
        options: The model options.
        field: The request field the color is in, for errors.
        key: The palette key the color belongs to, for errors.
        index: The entry index in `colors`, `gradient` or `segments`, which
            becomes the error's `column`.

    Returns:
        An `HSBK` or `RGBf` in the working model, or a `Special` for the
        `turn_off` and `use_current` keywords.

    Raises:
        ColorError: The color is invalid, unknown, ambiguous or out of range.
    """
    where = _Where(field, key, index)
    native: WorkingColor | Special
    if isinstance(value, str):
        native = _parse_string(value, where)
    elif isinstance(value, list | tuple):
        native = _parse_list(cast("list[object]", value), where, options)
    elif isinstance(value, dict):
        native = _parse_dict(cast("dict[object, object]", value), where, options)
    else:
        raise where.invalid(value, "", "A color is a string, an array or a dict.")
    if isinstance(native, Special):
        return native
    if working == "hsbk" and isinstance(native, RGBf):
        return rgbf_to_hsbk(native, options.rgb_white_kelvin)
    if working == "rgb" and isinstance(native, HSBK):
        return hsbk_to_rgbf(native, options.rgb_white_kelvin)
    return native
