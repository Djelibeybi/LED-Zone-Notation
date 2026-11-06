"""The text preview: zones back to a readable `pixels` and `palette`.

The preview writes one character per zone, so parsing it back at the same
dimensions gives every gap exactly its own length. Fades and runs are found
on the zone values first, then the letter colors are merged into keys.

There is no size limit; the work is bounded instead. The fade search is greedy,
O(W²) per row of W zones, and each merge pass stops once it has more groups
than keys, O(62 N) for N distinct letter colors.
"""

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from types import MappingProxyType
from typing import cast, get_args

from led_zone_notation.colors.blend import blend
from led_zone_notation.colors.convert import delta_e_2000, to_lab
from led_zone_notation.colors.inputs import ColorOptions, parse_color
from led_zone_notation.colors.types import (
    HSBK,
    RGB,
    TURN_OFF_HSBK,
    TURN_OFF_RGBF,
    XY,
    ReadColor,
    ReadMode,
    Special,
)
from led_zone_notation.dimensions import Layout, parse_dimensions
from led_zone_notation.errors import FitError
from led_zone_notation.output import (
    ColorMode,
    Zones,
    check_choice,
    to_color_mode,
)
from led_zone_notation.preview.keys import KEYS, assign_keys, color_initial

_CLOSE = 1.0  # ΔE CIEDE2000 for fades and runs
_TURN_OFF = {"hsbk": TURN_OFF_HSBK, "rgb": TURN_OFF_RGBF}

Lab = tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class Preview:
    """A readable `pixels` and `palette` for some zones.

    Parse it back as a request to get zones close to the ones described. It
    is a picture in text, not an exact copy: use `colors` for that.

    Attributes:
        notation_version: The notation version the zones declared, or
            `"1.0"`.
        pixels: One row of characters per row of zones, one per zone.
        palette: Each key used in `pixels`, in order of first appearance,
            with its color in the preview's color mode: an HSBK mapping, a
            `"#rrggbb"` string or an xy mapping. It is read-only, as are the
            mappings in it; `to_dict()` gives plain dicts.

    A preview is immutable, and it compares equal to another preview with
    the same values. It isn't hashable.
    """

    notation_version: str
    pixels: tuple[str, ...]
    palette: Mapping[str, object]

    # The palette can't be hashed, so neither can a preview. Compare them.
    __hash__ = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        palette = {
            key: MappingProxyType(dict(cast("Mapping[str, object]", value)))
            if isinstance(value, Mapping)
            else value
            for key, value in self.palette.items()
        }
        object.__setattr__(self, "pixels", tuple(self.pixels))
        object.__setattr__(self, "palette", MappingProxyType(palette))

    def to_dict(self) -> dict[str, object]:
        """Return the preview as a request that `ZoneNotation.parse` reads.

        The result is plain data, a new copy each time, that `json.dumps`
        accepts.
        """
        return {
            "notation_version": self.notation_version,
            "pixels": list(self.pixels),
            "palette": {
                key: dict(cast("Mapping[str, object]", value))
                if isinstance(value, Mapping)
                else value
                for key, value in self.palette.items()
            },
        }


class _Colors:
    """Read colors with their CIELAB values, computed once each."""

    __slots__ = ("_labs", "_white")

    def __init__(self, rgb_white_kelvin: int) -> None:
        self._white = rgb_white_kelvin
        self._labs: dict[ReadColor, Lab] = {}

    def lab(self, c: ReadColor) -> Lab:
        if c not in self._labs:
            self._labs[c] = to_lab(c, self._white)
        return self._labs[c]

    def distance(self, zone: ReadColor, reference: ReadColor) -> float:
        return delta_e_2000(self.lab(zone), self.lab(reference))

    def distance_once(self, zone: ReadColor, reference: ReadColor) -> float:
        """Like `distance`, without keeping the CIELAB of `reference`.

        For blends, which are each used once, so the cache doesn't grow with
        every fade tried.
        """
        return delta_e_2000(self.lab(zone), to_lab(reference, self._white))


def _to_read_color(
    value: object,
    index: int,
    read_mode: ReadMode,
    options: ColorOptions,
) -> ReadColor | None:
    """Convert one zone or color input into `read_mode`."""
    if value is None:
        return None
    if isinstance(value, HSBK | XY):
        value = value.to_dict()
    elif isinstance(value, RGB):
        value = value.to_list()
    color = parse_color(
        value, read_mode=read_mode, options=options, field="colors", index=index
    )
    if color is Special.USE_CURRENT:
        return None
    if color is Special.TURN_OFF:
        return _TURN_OFF[read_mode]
    return color


def _fade_end(row: list[ReadColor | None], a: int, colors: _Colors) -> int | None:
    """Return the zone a fade from zone `a` ends on, if there is one.

    The search is greedy: it extends the end zone by zone while the fade stays
    valid and stops at the first end that fails, so it costs O(W²) for a row
    of W zones. An end close to the start isn't a fade, but the search goes
    on past it, so a slow fade is still found.
    """
    start = cast("ReadColor", row[a])
    found: int | None = None
    for j in range(a + 2, len(row)):
        end = row[j]
        if end is None:
            break
        if colors.distance(end, start) <= _CLOSE:
            continue
        if not all(
            colors.distance_once(
                cast("ReadColor", row[k]),
                cast("ReadColor", blend(start, end, Fraction(k - a, j - a))),
            )
            <= _CLOSE
            for k in range(a + 1, j)
        ):
            break
        found = j
    return found


def _describe_row(
    row: list[ReadColor | None], colors: _Colors
) -> list[str | ReadColor]:
    """Return one item per zone: an operator, or a read color for a letter.

    A `-` run is compared against its anchor letter, not the zone before it,
    so slow drift can't build up and parsing back repeats the anchor exactly.
    """
    out: list[str | ReadColor] = ["?" if row[0] is None else row[0]]
    a = 0
    while a < len(row) - 1:
        here, after = row[a], row[a + 1]
        if here is None or after is None:
            out.append("?" if after is None else after)
            a += 1
            continue
        end = _fade_end(row, a, colors)
        if end is not None:
            if out[a] == "-":  # a fade can't follow `-`, so write the anchor
                out[a] = here
            out.extend(["~"] * (end - a - 1))
            out.append(cast("ReadColor", row[end]))
            a = end
        elif colors.distance(after, here) <= _CLOSE:
            out.append("-")
            row[a + 1] = here  # the anchor stays
            a += 1
        else:
            out.append(after)
            a += 1
    return out


def _tolerances() -> Iterator[float]:
    """Yield the merge tolerances: 0 (identical only), then 1, 2, 3, 5, 8, …"""
    yield 0.0
    small, large = 1, 2
    yield small
    while True:
        yield large
        small, large = large, small + large


def _merge(
    letters: list[ReadColor], colors: _Colors
) -> tuple[list[ReadColor], dict[ReadColor, int]]:
    """Group the letter colors so that they fit in the 62 keys.

    Returns each group's color and the group of every letter color. Groups
    are in order of first appearance, and a group's color is its first color,
    unaveraged. A color joins the first group whose color is within the
    tolerance. Only identical colors merge while the groups fit in the keys;
    the tolerance loosens only when they don't.

    Groups only ever grow during a pass, so a pass stops as soon as it has
    more groups than keys. Each color is then compared with at most 62
    groups, and a pass costs O(62 N) for N distinct colors.
    """
    distinct = list(dict.fromkeys(letters))  # identical colors are one entry
    for tolerance in _tolerances():
        groups: list[ReadColor] = []
        member: dict[ReadColor, int] = {}
        for c in distinct:
            if len(groups) > len(KEYS):
                break
            index = next(
                (
                    i
                    for i, rep in enumerate(groups)
                    if tolerance > 0 and colors.distance(c, rep) <= tolerance
                ),
                len(groups),
            )
            if index == len(groups):
                groups.append(c)
            member[c] = index
        if len(groups) <= len(KEYS):
            return groups, member
    raise AssertionError("unreachable")  # pragma: no cover


def _palette_value(
    c: ReadColor, color_mode: ColorMode, rgb_white_kelvin: int
) -> object:
    value = to_color_mode(c, color_mode, rgb_white_kelvin)
    if isinstance(value, RGB):
        return value.to_hex()
    return value.to_dict()


def check_choices(layout: object, color_mode: object) -> None:
    """Raise `ValueError` for a `layout` or `color_mode` that isn't a choice."""
    check_choice("layout", layout, get_args(Layout))
    check_choice("color_mode", color_mode, (*get_args(ColorMode), None))


def _is_zones(value: object) -> bool:
    """Whether `value` is a `Zones` or a sequence of colors, not a string."""
    if isinstance(value, str | bytes | bytearray):
        return False
    return isinstance(value, Zones | Sequence)


def prepare_zones(
    zones: Zones | Sequence[object | None],
    *,
    dimensions: str | tuple[int, int] | None,
    read_mode: ReadMode,
    options: ColorOptions,
) -> tuple[int, int, list[ReadColor | None]]:
    """Return the width, the height and the zones as read colors.

    Shared by the text and image previews, so both reject the same inputs. A
    `Zones` gives its own dimensions; given `dimensions` must match them.
    """
    if not _is_zones(zones):
        kind = type(zones).__name__
        msg = f"zones must be a sequence of colors, not a {kind}; pass [color] for one"
        raise ValueError(msg)
    if isinstance(zones, Zones):
        own = (zones.width, zones.height)
        width, height = parse_dimensions(own if dimensions is None else dimensions)
        if (width, height) != own:
            msg = (
                f"dimensions {width}x{height} don't match the zones, which are "
                f"{own[0]}x{own[1]}; leave dimensions out to use the zones' own"
            )
            raise ValueError(msg)
        items: Sequence[object | None] = zones.flat()
    else:
        if dimensions is None:
            msg = "dimensions is required unless zones is a Zones"
            raise ValueError(msg)
        width, height = parse_dimensions(dimensions)
        items = zones
    expected, actual = width * height, len(items)
    if actual != expected:
        raise FitError(
            "wrong_color_count",
            f"There are {actual} zones and the dimensions need {expected}.",
            field="colors",
            placeholders={"expected": expected, "actual": actual},
        )
    flat = [_to_read_color(v, i, read_mode, options) for i, v in enumerate(items)]
    return width, height, flat


def preview_zones(
    width: int,
    height: int,
    flat: list[ReadColor | None],
    *,
    color_mode: ColorMode | None,
    read_mode: ReadMode,
    options: ColorOptions,
    notation_version: str,
) -> Preview:
    """Describe zones that `prepare_zones` has already checked and converted."""
    colors = _Colors(options.rgb_white_kelvin)
    rows = [
        _describe_row(flat[r * width : (r + 1) * width], colors) for r in range(height)
    ]
    letters = [item for row in rows for item in row if not isinstance(item, str)]
    groups, member = _merge(letters, colors)
    white = options.rgb_white_kelvin
    keys = assign_keys([color_initial(c, white) for c in groups])
    chosen = read_mode if color_mode is None else color_mode
    return Preview(
        notation_version,
        tuple(
            "".join(i if isinstance(i, str) else keys[member[i]] for i in row)
            for row in rows
        ),
        {
            key: _palette_value(c, chosen, white)
            for key, c in zip(keys, groups, strict=True)
        },
    )


def describe(
    zones: Zones | Sequence[object | None],
    *,
    dimensions: str | tuple[int, int] | None,
    layout: Layout,
    color_mode: ColorMode | None,
    read_mode: ReadMode,
    options: ColorOptions,
    notation_version: str,
) -> Preview:
    """Describe zones as a preview. See `ZoneNotation.describe`.

    `notation_version` is used when `zones` is a sequence; a `Zones` carries
    its own.
    """
    check_choices(layout, color_mode)
    width, height, flat = prepare_zones(
        zones, dimensions=dimensions, read_mode=read_mode, options=options
    )
    if isinstance(zones, Zones):
        notation_version = zones.notation_version
    return preview_zones(
        width,
        height,
        flat,
        color_mode=color_mode,
        read_mode=read_mode,
        options=options,
        notation_version=notation_version,
    )
