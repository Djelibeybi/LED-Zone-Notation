"""Color classes shared across the library."""

import enum
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class HSBK:
    """A color as hue, saturation, brightness and kelvin.

    Hue is in degrees (0-360), saturation and brightness are percentages
    (0-100) and kelvin is a whole number.
    """

    hue: float
    saturation: float
    brightness: float
    kelvin: int

    def to_dict(self) -> dict[str, float | int]:
        """Return the color as a dict with `hue`, `saturation`, `brightness`
        and `kelvin` keys."""
        return {
            "hue": self.hue,
            "saturation": self.saturation,
            "brightness": self.brightness,
            "kelvin": self.kelvin,
        }


@dataclass(frozen=True, slots=True)
class RGB:
    """A color as whole-number red, green and blue channels (0-255)."""

    red: int
    green: int
    blue: int

    def to_list(self) -> list[int]:
        """Return the channels as `[red, green, blue]`."""
        return [self.red, self.green, self.blue]

    def to_hex(self) -> str:
        """Return the color as a lowercase `#rrggbb` string."""
        return f"#{self.red:02x}{self.green:02x}{self.blue:02x}"


@dataclass(frozen=True, slots=True)
class XY:
    """A color as CIE 1931 xy chromaticity plus a brightness percentage."""

    x: float
    y: float
    brightness: float

    def to_dict(self) -> dict[str, float]:
        """Return the color as a dict with `x`, `y` and `brightness` keys."""
        return {"x": self.x, "y": self.y, "brightness": self.brightness}


@dataclass(frozen=True, slots=True)
class RGBf:
    """Real-valued RGB on 0-255, a color read in the `"rgb"` mode (private)."""

    red: float
    green: float
    blue: float


class Special(enum.Enum):
    """Keywords that stand in for a concrete color (private)."""

    TURN_OFF = "turn_off"
    USE_CURRENT = "use_current"


# The color modes a reader can read colors into, and a color read into one.
ReadMode = Literal["hsbk", "rgb"]
ReadColor = HSBK | RGBf

# `turn_off` as a concrete color: black, at the default kelvin.
TURN_OFF_HSBK = HSBK(0.0, 0.0, 0.0, 3500)
TURN_OFF_RGBF = RGBf(0.0, 0.0, 0.0)
