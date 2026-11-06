"""Output a fitted pattern as zones in a color type (SPEC.md section 8)."""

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
    Special,
    WorkingColor,
)
from led_zone_notation.dimensions import Layout, parse_dimensions
from led_zone_notation.errors import shown
from led_zone_notation.fit import Blend, Cell, fit

if TYPE_CHECKING:  # pattern.py imports this module
    from led_zone_notation.pattern import Pattern

ColorType = Literal["hsbk", "rgb", "cie"]
OutputFormat = Literal["python", "json"]
Zone = HSBK | RGB | XY | None

_TURN_OFF_RGB = RGB(0, 0, 0)
_TURN_OFF_XY = XY(0.3127, 0.3290, 0.0)


@dataclass(frozen=True, slots=True)
class Zones:
    """The zones of a pattern fitted to dimensions, in one color type.

    Attributes:
        width: The number of zones in each row.
        height: The number of rows.
        color_type: The color type of every zone: `"hsbk"`, `"rgb"` or `"cie"`.
        rows: One tuple per row, from top to bottom. A zone is an `HSBK`, an
            `RGB` or an `XY` to match `color_type`, or `None` to leave the
            zone as it is.
        notation_version: The notation version the pattern declared.
    """

    width: int
    height: int
    color_type: ColorType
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
            "color_type": self.color_type,
            "rows": [[_plain(zone) for zone in row] for row in self.rows],
        }


def _plain(zone: Zone) -> dict[str, float | int] | list[int] | None:
    if isinstance(zone, RGB):
        return zone.to_list()
    return None if zone is None else zone.to_dict()


def to_color_type(
    color: WorkingColor, color_type: ColorType, rgb_white_kelvin: int
) -> HSBK | RGB | XY:
    """Convert a working color into an output color type (SPEC.md 8.6, 8.7)."""
    if color_type == "hsbk":
        if isinstance(color, HSBK):
            return color
        return rgbf_to_hsbk(color, rgb_white_kelvin)
    rgbf = hsbk_to_rgbf(color, rgb_white_kelvin) if isinstance(color, HSBK) else color
    return rgbf_to_rgb(rgbf) if color_type == "rgb" else rgbf_to_xy(rgbf)


def _turn_off(color_type: ColorType) -> Zone:
    if color_type == "hsbk":
        return TURN_OFF_HSBK
    return _TURN_OFF_RGB if color_type == "rgb" else _TURN_OFF_XY


def _resolve(cell: Cell, color_type: ColorType, rgb_white_kelvin: int) -> Zone:
    if cell is None:
        return None
    if isinstance(cell, Blend):
        cell = blend(cell.start, cell.end, cell.t)
    if isinstance(cell, Special):
        return _turn_off(color_type)
    return to_color_type(cell, color_type, rgb_white_kelvin)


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
    color_type: ColorType | None,
    format: OutputFormat,
) -> Zones | str:
    """Fit a pattern and output it. See `Pattern.output`."""
    check_choice("layout", layout, get_args(Layout))
    check_choice("color_type", color_type, (*get_args(ColorType), None))
    check_choice("format", format, get_args(OutputFormat))
    width, height = parse_dimensions(dimensions)
    chosen = pattern.working if color_type is None else color_type
    rgb_white_kelvin = pattern.options.rgb_white_kelvin
    rows = tuple(
        tuple(_resolve(cell, chosen, rgb_white_kelvin) for cell in row)
        for row in fit(pattern, width, height, layout)
    )
    zones = Zones(width, height, chosen, rows, pattern.notation_version)
    return json.dumps(zones.to_dict()) if format == "json" else zones
