"""Dimensions and layouts (SPEC.md section 1)."""

import re
import sys
from typing import Literal

from led_zone_notation.errors import NotationError, shown

Layout = Literal["linear", "loop"]

_DIMENSIONS = re.compile(r"([0-9]+)[xX×]([0-9]+)")


def _invalid(value: object) -> NotationError:
    return NotationError(
        "invalid_dimensions",
        f"Dimensions {shown(value)} must be WxH, or a pair of whole numbers, "
        "each at least 1.",
        field="dimensions",
        placeholders={"dimensions": value},
    )


def _checked(width: object, height: object, value: object) -> tuple[int, int]:
    if (
        isinstance(width, bool)
        or isinstance(height, bool)
        or not isinstance(width, int)
        or not isinstance(height, int)
        or not 1 <= width <= sys.maxsize
        or not 1 <= height <= sys.maxsize
    ):
        raise _invalid(value)
    return width, height


def parse_dimensions(value: str | tuple[int, int]) -> tuple[int, int]:
    """Read dimensions as `(width, height)`.

    Args:
        value: `"WxH"` with the separator `x`, `X` or `×`, ASCII digits only
            and no spaces, or a pair of `int` (not `bool`).

    Returns:
        The width and the height, each from 1 to `sys.maxsize`. A larger
        number can't be the length of a row, so it is invalid too.

    Raises:
        NotationError: `invalid_dimensions`, with `field` set to
            `dimensions`.
    """
    if isinstance(value, str):
        match = _DIMENSIONS.fullmatch(value)
        if match is None:
            raise _invalid(value)
        try:
            width, height = int(match[1]), int(match[2])
        except ValueError:  # More digits than Python reads as one integer.
            raise _invalid(value) from None
        return _checked(width, height, value)
    if isinstance(value, tuple) and len(value) == 2:  # pyright: ignore[reportUnnecessaryIsInstance]
        return _checked(value[0], value[1], value)
    raise _invalid(value)
