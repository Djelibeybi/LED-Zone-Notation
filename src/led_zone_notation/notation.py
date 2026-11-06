"""`ZoneNotation`, the configured reader that parses requests into patterns."""

import re
from collections.abc import Mapping, Sequence
from typing import Final, Literal, cast, overload

from led_zone_notation.colors.inputs import KELVIN_MAX, KELVIN_MIN, ColorOptions
from led_zone_notation.dimensions import Layout
from led_zone_notation.errors import (
    NotationError,
    ZoneNotationError,
    shown,
    shown_text,
)
from led_zone_notation.forms import (
    Form,
    parse_colors,
    parse_gradient,
    parse_pixels,
    parse_segments,
)
from led_zone_notation.output import ColorMode, Zones
from led_zone_notation.pattern import Pattern
from led_zone_notation.preview.image import render_image
from led_zone_notation.preview.text import Preview, describe

NOTATION_VERSION: Final[str] = "1.0"

_SUPPORTED_MAJOR, _SUPPORTED_MINOR = (int(p) for p in NOTATION_VERSION.split("."))
_VERSION = re.compile(r"([0-9]{1,9})\.([0-9]{1,9})")
_FIELDS = ("pixels", "palette", "colors", "gradient", "segments", "notation_version")
_FORMS = ("pixels", "colors", "gradient", "segments")

# Below this, the kelvin white for RGB white has a zero channel (SPEC.md 8.2).
_RGB_WHITE_KELVIN_MIN = 1904


def _invalid_request(expected: str, field: str | None = None) -> NotationError:
    where = "The request" if field is None else field
    return NotationError(
        "invalid_request",
        f"{where} must be {expected}.",
        field=field,
        placeholders={"expected": expected},
    )


def _is_array(value: object) -> bool:
    return isinstance(value, list | tuple)


def _request(data: object) -> Mapping[object, object]:
    """Return `data` as a mapping, or raise `invalid_request`."""
    if not isinstance(data, Mapping):
        raise _invalid_request("a mapping")
    return cast("Mapping[object, object]", data)


def _check_option(name: str, value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"{name} must be a whole number of kelvin, not {shown(value)}"
        raise ValueError(msg)
    low = _RGB_WHITE_KELVIN_MIN if name == "rgb_white_kelvin" else KELVIN_MIN
    if not low <= value <= KELVIN_MAX:
        msg = f"{name} must be from {low} to {KELVIN_MAX} kelvin, not {shown(value)}"
        raise ValueError(msg)
    return value


def _version(data: Mapping[object, object]) -> tuple[str, bool]:
    """Return the declared version, and whether it is a newer minor version."""
    if "notation_version" not in data:
        return NOTATION_VERSION, False
    declared = data["notation_version"]
    match = _VERSION.fullmatch(declared) if isinstance(declared, str) else None
    if match is None:
        raise NotationError(
            "invalid_notation_version",
            f"notation_version {shown(declared)} must be a string of the form "
            "'<major>.<minor>', such as '1.0'.",
            placeholders={"declared": declared},
        )
    major, minor = int(match[1]), int(match[2])
    if major != _SUPPORTED_MAJOR:
        raise NotationError(
            "unsupported_notation_version",
            f"Notation {declared} is not supported; "
            f"this reader supports {NOTATION_VERSION}.",
            placeholders={"declared": declared, "supported": NOTATION_VERSION},
        )
    return cast("str", declared), minor > _SUPPORTED_MINOR


def _form_name(data: Mapping[object, object]) -> str:
    """Count the forms and return the one the request holds."""
    present = [
        name
        for name in _FORMS
        if name in data or (name == "pixels" and "palette" in data)
    ]
    if not present:
        raise NotationError(
            "no_form",
            "The request needs one of pixels with palette, colors, gradient "
            "or segments.",
        )
    if len(present) > 1:
        forms = ", ".join(present)
        raise NotationError(
            "multiple_forms",
            f"The request holds more than one form: {forms}.",
            placeholders={"forms": forms},
        )
    if present == ["pixels"]:
        if "palette" not in data:
            raise NotationError(
                "pixels_without_palette",
                "pixels needs a palette.",
                field="pixels",
            )
        if "pixels" not in data:
            raise NotationError(
                "palette_without_pixels",
                "palette is only used with pixels.",
                field="palette",
            )
    return present[0]


class ZoneNotation:
    """A reader configured with a color mode and its model options.

    Args:
        color_mode: The color mode, `"hsbk"` or `"rgb"`. Every color is
            converted into it when a pattern is parsed, and every blend is
            computed in it. Outputs default to it.
        rgb_white_kelvin: The kelvin that RGB white stands for, from 1904 to
            10000.
        white_kelvin: The kelvin of the RGBW white channel, from 1000 to 10000.
        cold_white_kelvin: The kelvin of the RGBWW cold white channel, from
            1000 to 10000.
        warm_white_kelvin: The kelvin of the RGBWW warm white channel, from
            1000 to 10000.

    Raises:
        ValueError: `color_mode` or an option is not valid. This is a mistake
            in the program, not in a pattern, so it isn't a
            `ZoneNotationError`.
    """

    __slots__ = ("_color_mode", "_options")

    def __init__(
        self,
        color_mode: Literal["hsbk", "rgb"] = "hsbk",
        *,
        rgb_white_kelvin: int = 6500,
        white_kelvin: int = 4000,
        cold_white_kelvin: int = 6500,
        warm_white_kelvin: int = 2700,
    ) -> None:
        given: object = color_mode
        if given not in ("hsbk", "rgb"):
            msg = f"color_mode must be 'hsbk' or 'rgb', not {shown(given)}"
            raise ValueError(msg)
        self._color_mode: Literal["hsbk", "rgb"] = color_mode
        options: dict[str, object] = {
            "rgb_white_kelvin": rgb_white_kelvin,
            "white_kelvin": white_kelvin,
            "cold_white_kelvin": cold_white_kelvin,
            "warm_white_kelvin": warm_white_kelvin,
        }
        self._options = ColorOptions(
            **{name: _check_option(name, value) for name, value in options.items()}
        )

    @property
    def color_mode(self) -> Literal["hsbk", "rgb"]:
        """The color mode, `"hsbk"` or `"rgb"`. Read-only."""
        return self._color_mode

    @property
    def options(self) -> ColorOptions:
        """The checked model options, as an immutable `ColorOptions`."""
        return self._options

    def __repr__(self) -> str:
        return f"ZoneNotation({self.color_mode!r}, options={self.options!r})"

    def parse(self, data: Mapping[str, object]) -> Pattern:
        """Read and check a request, and return its pattern.

        Args:
            data: The request: a mapping holding exactly one form.

        Returns:
            An immutable `Pattern` with every color in the reader's color mode.

        Raises:
            NotationError: The request, a row, the gradient or a segment is
                malformed.
            ColorError: A color is invalid, unknown, ambiguous or out of range.
        """
        request = _request(data)
        declared, newer = _version(request)
        try:
            form = self._form(request)
        except ZoneNotationError as err:
            if newer:
                raise err.with_note(
                    f"This pattern declares notation {declared}; "
                    f"this reader supports {NOTATION_VERSION}."
                ) from err
            raise
        return Pattern(form, self.color_mode, self.options, declared)

    def describe(
        self,
        zones: Zones | Sequence[object | None],
        *,
        dimensions: str | tuple[int, int] | None = None,
        layout: Layout = "linear",
        color_mode: ColorMode | None = None,
    ) -> Preview:
        """Describe zones as a readable preview: a `pixels` and a `palette`.

        Zones are converted into the reader's color mode, and fades are judged
        with its blend. Parsing the preview back at the same dimensions gives
        every zone within ΔE 1.0 of the original while the letter colors fit
        in the 62 keys. The bound holds before RGB rounding: an RGB palette,
        the default for an `"rgb"` reader, is 8-bit `"#rrggbb"` and can move a
        zone a little further, so pass `color_mode="hsbk"` to keep it. A
        preview is not an exact copy: use `colors` for that.

        There is no size limit. Fades are searched for greedily, which costs up
        to O(W²) blend checks per row of W zones, so a long fade takes longer
        than a random row. From an event loop, such as Home Assistant's, run
        `describe` in an executor.

        Args:
            zones: A `Zones`, or one color per zone in row-major order. Each
                is any color input, an `HSBK`, `RGB` or `XY`, `"turn_off"`,
                or `None` (or `"use_current"`) to leave it as it is.
            dimensions: `"WxH"` or a `(width, height)` pair. Optional for a
                `Zones`, which carries its own; given with one, they must
                match it.
            layout: `"linear"` or `"loop"`. Fades are not looked for across
                the seam, so the preview is the same for both.
            color_mode: The color mode of the palette values: `"hsbk"`
                (dicts), `"rgb"` (`"#rrggbb"`) or `"xy"` (dicts). The default
                is the reader's color mode.

        Returns:
            A `Preview` that `parse` reads, as `preview.to_dict()`.

        Raises:
            NotationError: The dimensions are invalid.
            FitError: `wrong_color_count`, when the number of zones is not
                width × height.
            ColorError: A color in the sequence is invalid.
            ValueError: `layout` or `color_mode` is not one of its choices,
                `zones` is not a `Zones` or a sequence (a `str` or `bytes`
                counts as not one), `dimensions` is missing for a sequence, or
                `dimensions` don't match a `Zones`.
        """
        return describe(
            zones,
            dimensions=dimensions,
            layout=layout,
            color_mode=color_mode,
            read_mode=self.color_mode,
            options=self.options,
            notation_version=NOTATION_VERSION,
        )

    @overload
    def render(
        self,
        zones: Zones | Sequence[object | None],
        *,
        dimensions: str | tuple[int, int] | None = None,
        layout: Layout = "linear",
        image: Literal["svg"] = "svg",
        annotate: bool = False,
        color_mode: ColorMode | None = None,
    ) -> str: ...

    @overload
    def render(
        self,
        zones: Zones | Sequence[object | None],
        *,
        dimensions: str | tuple[int, int] | None = None,
        layout: Layout = "linear",
        image: Literal["png"],
        annotate: Literal[False] = False,
        color_mode: ColorMode | None = None,
    ) -> bytes: ...

    def render(
        self,
        zones: Zones | Sequence[object | None],
        *,
        dimensions: str | tuple[int, int] | None = None,
        layout: Layout = "linear",
        image: Literal["svg", "png"] = "svg",
        annotate: bool = False,
        color_mode: ColorMode | None = None,
    ) -> str | bytes:
        """Draw zones as LED dots in an SVG or a PNG.

        Each zone is a dot with a glow on a `#111` background, and a zone left
        as it is (`None`) is hatched. A `"loop"` draws each row as a ring that
        starts at the top and runs clockwise.

        `render` blocks while it draws, and with `annotate` it also runs
        `describe`. From an event loop, such as Home Assistant's, run it in an
        executor.

        Args:
            zones: A `Zones`, or one color per zone in row-major order, as for
                `describe`.
            dimensions: `"WxH"` or a `(width, height)` pair, as for
                `describe`.
            layout: `"linear"` or `"loop"`.
            image: `"svg"` (text) or `"png"` (bytes, plain dots only).
            annotate: SVG only. Write each row's `pixels` under it, one
                character under each dot, and a legend below with one line per
                key, `KEY: value` in `color_mode`, then `? leave as is`. They
                are the same `pixels` and `palette` that `describe` returns.
            color_mode: The color mode of the legend values. The default is
                the reader's color mode.

        Returns:
            The SVG document as a string, or the PNG file as bytes.

        Raises:
            NotationError: The dimensions are invalid.
            FitError: `wrong_color_count`, when the number of zones is not
                width × height.
            ColorError: A color in the sequence is invalid.
            ValueError: `layout`, `image` or `color_mode` is not one of its
                choices, `annotate` is set with `image="png"`, `zones` or
                `dimensions` are wrong as for `describe`, or a PNG would be
                over 16,777,216 pixels (4096 × 4096).
        """
        return render_image(
            zones,
            dimensions=dimensions,
            layout=layout,
            color_mode=color_mode,
            image=image,
            annotate=annotate,
            read_mode=self.color_mode,
            options=self.options,
            notation_version=NOTATION_VERSION,
        )

    def _form(self, data: Mapping[object, object]) -> Form:
        for key in data:
            if key not in _FIELDS:
                name = shown_text(key)
                raise NotationError(
                    "unknown_field",
                    f"{shown(name)} is not a request field.",
                    key=name,
                    placeholders={"field": name},
                )
        name = _form_name(data)
        read_mode, options = self.color_mode, self.options
        if name == "pixels":
            rows, palette = data["pixels"], data["palette"]
            if not _is_array(rows) or not all(
                isinstance(row, str) for row in cast("Sequence[object]", rows)
            ):
                raise _invalid_request("an array of strings", "pixels")
            if not isinstance(palette, Mapping):
                raise _invalid_request("an object", "palette")
            return parse_pixels(
                cast("Sequence[str]", rows),
                cast("Mapping[object, object]", palette),
                read_mode,
                options,
            )
        value = data[name]
        if not _is_array(value):
            raise _invalid_request("an array", name)
        entries = cast("Sequence[object]", value)
        if name == "colors":
            return parse_colors(entries, read_mode, options)
        if name == "gradient":
            return parse_gradient(entries, read_mode, options)
        return parse_segments(entries, read_mode, options)
