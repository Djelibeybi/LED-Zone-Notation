"""A parsed, checked pattern that doesn't yet know its dimensions."""

from dataclasses import dataclass
from typing import Literal

from led_zone_notation.colors.inputs import ColorOptions
from led_zone_notation.forms import Form


@dataclass(frozen=True, slots=True)
class Pattern:
    """A request that has been read and checked, ready to fit to dimensions.

    Attributes:
        form: The request's form, with every color in the working model.
        working: The working model the colors were converted into.
        options: The model options the pattern was read with.
        notation_version: The version the request declared, or `"1.0"`.
    """

    form: Form
    working: Literal["hsbk", "rgb"]
    options: ColorOptions
    notation_version: str
