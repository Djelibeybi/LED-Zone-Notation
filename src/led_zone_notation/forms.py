"""The four request forms and how each is read (SPEC.md sections 3 and 6)."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import cast

from led_zone_notation.colors.inputs import ColorOptions, parse_color
from led_zone_notation.colors.types import ReadColor, ReadMode, Special
from led_zone_notation.errors import NotationError, shown, shown_text
from led_zone_notation.pixels import Token, tokenize_row

_RESERVED = frozenset("-~/*? ")


@dataclass(frozen=True, slots=True)
class PixelsForm:
    """`pixels` with `palette`: one tuple of tokens per row."""

    rows: tuple[tuple[Token, ...], ...]


@dataclass(frozen=True, slots=True)
class ColorsForm:
    """`colors`: one color per zone in zone order.

    An entry may be `Special.USE_CURRENT`, which leaves its zone as is.
    """

    colors: tuple[ReadColor | Special, ...]


@dataclass(frozen=True, slots=True)
class GradientForm:
    """`gradient`: one or more stops, never `Special.USE_CURRENT`."""

    stops: tuple[ReadColor | Special, ...]


@dataclass(frozen=True, slots=True)
class Segment:
    """One span of each row, in percent, with a color.

    Attributes:
        start: Where the segment starts, as an exact value from 0 to 100.
        end: Where it ends. `start > end` wraps across the seam on a loop.
        color: The segment's color, which may be `Special.USE_CURRENT`.
        index: The segment's index in `segments`, for errors at output.
    """

    start: Fraction
    end: Fraction
    color: ReadColor | Special
    index: int


@dataclass(frozen=True, slots=True)
class SegmentsForm:
    """`segments`: spans of each row, where later segments win."""

    segments: tuple[Segment, ...]


Form = PixelsForm | ColorsForm | GradientForm | SegmentsForm


def parse_pixels(
    rows: Sequence[str],
    palette: Mapping[object, object],
    read_mode: ReadMode,
    options: ColorOptions,
) -> PixelsForm:
    """Check the palette in key order, then tokenize the rows in order."""
    colors: dict[str, ReadColor | Special] = {}
    for key, value in palette.items():
        if not isinstance(key, str) or len(key) != 1 or key in _RESERVED:
            name = shown_text(key)
            raise NotationError(
                "invalid_palette_key",
                f"Palette key {shown(name)} must be one character that isn't an "
                "operator or a space.",
                field="palette",
                key=name,
                placeholders={"key": name},
            )
        colors[key] = parse_color(
            value, read_mode=read_mode, options=options, field="palette", key=key
        )
    return PixelsForm(
        tuple(tokenize_row(row, colors, row_index=i) for i, row in enumerate(rows))
    )


def parse_colors(
    entries: Sequence[object], read_mode: ReadMode, options: ColorOptions
) -> ColorsForm:
    """Parse each `colors` entry in order."""
    return ColorsForm(
        tuple(
            parse_color(
                entry, read_mode=read_mode, options=options, field="colors", index=i
            )
            for i, entry in enumerate(entries)
        )
    )


def parse_gradient(
    stops: Sequence[object], read_mode: ReadMode, options: ColorOptions
) -> GradientForm:
    """Parse each `gradient` stop in order, rejecting `use_current`."""
    if not stops:
        raise NotationError(
            "empty_gradient",
            "A gradient needs at least one stop.",
            field="gradient",
        )
    parsed: list[ReadColor | Special] = []
    for i, stop in enumerate(stops):
        color = parse_color(
            stop, read_mode=read_mode, options=options, field="gradient", index=i
        )
        if color is Special.USE_CURRENT:
            raise NotationError(
                "keep_in_gradient",
                f"Gradient stop {i} is use_current, which a gradient can't blend.",
                field="gradient",
                column=i,
                placeholders={"index": i},
            )
        parsed.append(color)
    return GradientForm(tuple(parsed))


def invalid_segment(index: int, reason: str) -> NotationError:
    """Build `invalid_segment` for the segment at `index`."""
    return NotationError(
        "invalid_segment",
        f"Segment {index} {reason}.",
        field="segments",
        column=index,
        placeholders={"index": index},
    )


def _bound(segment: Mapping[object, object], name: str, index: int) -> Fraction:
    value = segment.get(name)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise invalid_segment(index, f"needs a numeric {name}")
    article = "an" if name == "end" else "a"
    if isinstance(value, float) and not math.isfinite(value):
        raise invalid_segment(index, f"has {article} {name} that isn't finite")
    if not 0 <= value <= 100:
        raise invalid_segment(index, f"has {article} {name} outside 0 to 100")
    return Fraction(value)


def _segment(
    segment: object, index: int, read_mode: ReadMode, options: ColorOptions
) -> Segment:
    if not isinstance(segment, Mapping):
        raise invalid_segment(index, "isn't an object")
    fields = cast("Mapping[object, object]", segment)
    rest = {k: v for k, v in fields.items() if k not in ("start", "end")}
    if "color" in rest and len(rest) > 1:
        raise invalid_segment(index, "mixes color with inline color keys")
    if not rest:
        raise invalid_segment(index, "has no color")
    start = _bound(fields, "start", index)
    end = _bound(fields, "end", index)
    if start == end:
        raise invalid_segment(index, "starts where it ends")
    value = rest["color"] if "color" in rest else rest
    color = parse_color(
        value, read_mode=read_mode, options=options, field="segments", index=index
    )
    return Segment(start, end, color, index)


def parse_segments(
    segments: Sequence[object], read_mode: ReadMode, options: ColorOptions
) -> SegmentsForm:
    """Check and parse each segment in order.

    `start > end` is accepted here: it wraps on a loop and is an error on a
    linear layout, which only the output knows.
    """
    return SegmentsForm(
        tuple(
            _segment(segment, i, read_mode, options)
            for i, segment in enumerate(segments)
        )
    )
