"""A device-neutral notation for the colors across the zones of LED strips."""

from typing import Final

from led_zone_notation.colors import HSBK, RGB, XY
from led_zone_notation.errors import (
    ColorError,
    FitError,
    NotationError,
    ZoneNotationError,
)

NOTATION_VERSION: Final[str] = "1.0"

__version__ = "0.0.0"  # x-release-please-version

__all__ = [
    "HSBK",
    "NOTATION_VERSION",
    "RGB",
    "XY",
    "ColorError",
    "FitError",
    "NotationError",
    "ZoneNotationError",
    "__version__",
]
