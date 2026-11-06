"""A parsed, checked pattern that doesn't yet know its dimensions."""

from dataclasses import dataclass
from typing import Literal, overload

from led_zone_notation.colors.inputs import ColorOptions
from led_zone_notation.colors.types import ReadMode
from led_zone_notation.dimensions import Layout
from led_zone_notation.forms import Form
from led_zone_notation.output import ColorMode, OutputFormat, Zones, render
from led_zone_notation.preview.image import check_render_choices, render_image
from led_zone_notation.preview.text import Preview, check_choices, describe


@dataclass(frozen=True, slots=True)
class Pattern:
    """A request that has been read and checked, ready to fit to dimensions.

    It is immutable. Make one with `ZoneNotation.parse`.

    Attributes:
        color_mode: The color mode the colors were converted into, `"hsbk"` or
            `"rgb"`. Outputs default to it.
        options: The model options the pattern was read with.
        notation_version: The version the request declared, or `"1.0"`.
    """

    _form: Form
    color_mode: ReadMode
    options: ColorOptions
    notation_version: str

    @overload
    def output(
        self,
        *,
        dimensions: str | tuple[int, int],
        layout: Layout = "linear",
        color_mode: ColorMode | None = None,
        format: Literal["python"] = "python",
    ) -> Zones: ...

    @overload
    def output(
        self,
        *,
        dimensions: str | tuple[int, int],
        layout: Layout = "linear",
        color_mode: ColorMode | None = None,
        format: Literal["json"],
    ) -> str: ...

    def output(
        self,
        *,
        dimensions: str | tuple[int, int],
        layout: Layout = "linear",
        color_mode: ColorMode | None = None,
        format: OutputFormat = "python",
    ) -> Zones | str:
        """Fit the pattern to dimensions and output its zones.

        Args:
            dimensions: `"WxH"` (the separator is `x`, `X` or `×`) or a
                `(width, height)` pair, each at least 1.
            layout: `"linear"` or `"loop"`.
            color_mode: The color mode of the zones, `"hsbk"`, `"rgb"` or
                `"xy"`. The default is the pattern's `color_mode`.
            format: `"python"` for a `Zones`, or `"json"` for the text of
                `json.dumps(zones.to_dict())`.

        Returns:
            A `Zones`, or its JSON text when `format` is `"json"`.

        Raises:
            NotationError: The dimensions are invalid, a loop seam rule is
                broken, or a segment wraps on a linear layout.
            FitError: The pattern doesn't fit the dimensions.
            ValueError: `layout`, `color_mode` or `format` is not one of its
                choices. This is a mistake in the program, not in a pattern.
        """
        return render(
            self,
            dimensions=dimensions,
            layout=layout,
            color_mode=color_mode,
            format=format,
        )

    def describe(
        self,
        *,
        dimensions: str | tuple[int, int],
        layout: Layout = "linear",
        color_mode: ColorMode | None = None,
    ) -> Preview:
        """Output the pattern, then describe its zones as a preview.

        The same as `ZoneNotation.describe` on
        `pattern.output(dimensions=..., layout=...)`, and as slow for large
        dimensions: from an event loop, run it in an executor. The ΔE 1.0 bound
        holds before RGB rounding, as for `ZoneNotation.describe`.

        Args:
            dimensions: `"WxH"` or a `(width, height)` pair.
            layout: `"linear"` or `"loop"`.
            color_mode: The color mode of the palette values. The default is
                the pattern's `color_mode`.

        Returns:
            A `Preview` that carries the pattern's notation version.

        Raises:
            NotationError: The dimensions are invalid, or a loop seam rule is
                broken.
            FitError: The pattern doesn't fit the dimensions.
            ValueError: `layout` or `color_mode` is not one of its choices.
        """
        check_choices(layout, color_mode)
        zones = self.output(dimensions=dimensions, layout=layout)
        return describe(
            zones,
            dimensions=dimensions,
            layout=layout,
            color_mode=color_mode,
            read_mode=self.color_mode,
            options=self.options,
            notation_version=self.notation_version,
        )

    @overload
    def render(
        self,
        *,
        dimensions: str | tuple[int, int],
        layout: Layout = "linear",
        image: Literal["svg"] = "svg",
        annotate: bool = False,
        color_mode: ColorMode | None = None,
    ) -> str: ...

    @overload
    def render(
        self,
        *,
        dimensions: str | tuple[int, int],
        layout: Layout = "linear",
        image: Literal["png"],
        annotate: Literal[False] = False,
        color_mode: ColorMode | None = None,
    ) -> bytes: ...

    def render(
        self,
        *,
        dimensions: str | tuple[int, int],
        layout: Layout = "linear",
        image: Literal["svg", "png"] = "svg",
        annotate: bool = False,
        color_mode: ColorMode | None = None,
    ) -> str | bytes:
        """Output the pattern, then draw its zones as an SVG or a PNG.

        The same as `ZoneNotation.render` on
        `pattern.output(dimensions=..., layout=...)`. From an event loop, run
        it in an executor.

        Args:
            dimensions: `"WxH"` or a `(width, height)` pair.
            layout: `"linear"` or `"loop"`.
            image: `"svg"` (text) or `"png"` (bytes, plain dots only).
            annotate: SVG only. Add each row's `pixels` and a legend.
            color_mode: The color mode of the legend values. The default is
                the pattern's `color_mode`.

        Returns:
            The SVG document as a string, or the PNG file as bytes.

        Raises:
            NotationError: The dimensions are invalid, or a loop seam rule is
                broken.
            FitError: The pattern doesn't fit the dimensions.
            ValueError: `layout`, `image` or `color_mode` is not one of its
                choices, `annotate` is set with `image="png"`, or a PNG would
                be over 16,777,216 pixels (4096 × 4096).
        """
        check_render_choices(layout, color_mode, image, annotate)
        zones = self.output(dimensions=dimensions, layout=layout)
        return render_image(
            zones,
            dimensions=dimensions,
            layout=layout,
            color_mode=color_mode,
            image=image,
            annotate=annotate,
            read_mode=self.color_mode,
            options=self.options,
            notation_version=self.notation_version,
        )
