"""Output a fitted pattern as zones in a color mode (SPEC.md section 8)."""

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, get_args

from led_zone_notation.colors.blend import blend
from led_zone_notation.colors.convert import (
    hsbk_to_rgbf,
    rgbf_to_hsbk,
    rgbf_to_rgb,
    rgbf_to_xy,
)
from led_zone_notation.colors.types import (
    HSBK,
    RGB,
    TURN_OFF_HSBK,
    XY,
    ReadColor,
    Special,
)
from led_zone_notation.dimensions import Layout, parse_dimensions
from led_zone_notation.errors import shown
from led_zone_notation.fit import Blend, Cell, fit

if TYPE_CHECKING:  # pattern.py imports this module
    from led_zone_notation.pattern import Pattern

ColorMode = Literal["hsbk", "rgb", "xy"]
OutputFormat = Literal["python", "json"]
Zone = HSBK | RGB | XY | None

_TURN_OFF_RGB = RGB(0, 0, 0)
_TURN_OFF_XY = XY(0.3127, 0.3290, 0.0)


@dataclass(frozen=True, slots=True)
class Zones:
    """The zones of a pattern fitted to dimensions, in one color mode.

    Attributes:
        width: The number of zones in each row.
        height: The number of rows.
        color_mode: The color mode of every zone: `"hsbk"`, `"rgb"` or `"xy"`.
        rows: One tuple per row, from top to bottom. A zone is an `HSBK`, an
            `RGB` or an `XY` to match `color_mode`, or `None` to leave the
            zone as it is.
        notation_version: The notation version the pattern declared.
    """

    width: int
    height: int
    color_mode: ColorMode
    rows: tuple[tuple[HSBK | RGB | XY | None, ...], ...]
    notation_version: str

    def flat(self) -> tuple[HSBK | RGB | XY | None, ...]:
        """Return every zone in one tuple, row by row, top to bottom."""
        return tuple(zone for row in self.rows for zone in row)

    def to_dict(self) -> dict[str, object]:
        """Return the zones as plain data that `json.dumps` accepts.

        An `HSBK` or `XY` zone is a dict, an `RGB` zone is a list of three
        integers and a zone left as it is, is `None`.
        """
        return {
            "notation_version": self.notation_version,
            "width": self.width,
            "height": self.height,
            "color_mode": self.color_mode,
            "rows": [[_plain(zone) for zone in row] for row in self.rows],
        }


def _plain(zone: Zone) -> dict[str, float | int] | list[int] | None:
    if isinstance(zone, RGB):
        return zone.to_list()
    return None if zone is None else zone.to_dict()


def to_color_mode(
    color: ReadColor, color_mode: ColorMode, rgb_white_kelvin: int
) -> HSBK | RGB | XY:
    """Convert a read color into an output color mode (SPEC.md 8.6, 8.7)."""
    if color_mode == "hsbk":
        if isinstance(color, HSBK):
            return color
        return rgbf_to_hsbk(color, rgb_white_kelvin)
    rgbf = hsbk_to_rgbf(color, rgb_white_kelvin) if isinstance(color, HSBK) else color
    return rgbf_to_rgb(rgbf) if color_mode == "rgb" else rgbf_to_xy(rgbf)


def _turn_off(color_mode: ColorMode) -> Zone:
    if color_mode == "hsbk":
        return TURN_OFF_HSBK
    return _TURN_OFF_RGB if color_mode == "rgb" else _TURN_OFF_XY


def _resolve(cell: Cell, color_mode: ColorMode, rgb_white_kelvin: int) -> Zone:
    if cell is None:
        return None
    if isinstance(cell, Blend):
        cell = blend(cell.start, cell.end, cell.t)
    if isinstance(cell, Special):
        return _turn_off(color_mode)
    return to_color_mode(cell, color_mode, rgb_white_kelvin)


def check_choice(name: str, value: object, allowed: tuple[object, ...]) -> None:
    """Raise `ValueError` when an argument is not one of its choices."""
    if value not in allowed:
        choices = " or ".join(repr(a) for a in allowed)
        msg = f"{name} must be {choices}, not {shown(value)}"
        raise ValueError(msg)


def render(
    pattern: "Pattern",
    *,
    dimensions: str | tuple[int, int],
    layout: Layout,
    color_mode: ColorMode | None,
    format: OutputFormat,
) -> Zones | str:
    """Fit a pattern and output it. See `Pattern.output`."""
    check_choice("layout", layout, get_args(Layout))
    check_choice("color_mode", color_mode, (*get_args(ColorMode), None))
    check_choice("format", format, get_args(OutputFormat))
    width, height = parse_dimensions(dimensions)
    chosen = pattern.color_mode if color_mode is None else color_mode
    rgb_white_kelvin = pattern.options.rgb_white_kelvin
    rows = tuple(
        tuple(_resolve(cell, chosen, rgb_white_kelvin) for cell in row)
        for row in fit(pattern, width, height, layout)
    )
    zones = Zones(width, height, chosen, rows, pattern.notation_version)
    return json.dumps(zones.to_dict()) if format == "json" else zones
