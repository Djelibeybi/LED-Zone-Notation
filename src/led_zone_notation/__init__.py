"""A device-neutral notation for the colors across the zones of LED strips."""

from led_zone_notation.colors import HSBK, RGB, XY
from led_zone_notation.colors.inputs import ColorOptions
from led_zone_notation.errors import (
    ColorError,
    FitError,
    NotationError,
    ZoneNotationError,
)
from led_zone_notation.notation import NOTATION_VERSION, ZoneNotation
from led_zone_notation.output import Zones
from led_zone_notation.pattern import Pattern
from led_zone_notation.preview import Preview

__version__ = "0.0.0"  # x-release-please-version

__all__ = [
    "HSBK",
    "NOTATION_VERSION",
    "RGB",
    "XY",
    "ColorError",
    "ColorOptions",
    "FitError",
    "NotationError",
    "Pattern",
    "Preview",
    "ZoneNotation",
    "ZoneNotationError",
    "Zones",
    "__version__",
]
