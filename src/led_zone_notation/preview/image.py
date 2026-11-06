"""Image previews: zones drawn as LED dots in an SVG or a PNG.

One geometry function places every dot and caption, so the two formats agree.
The SVG adds a glow, hatching for zones left as they are, and, when asked, a
caption under each row and a legend. The PNG is plain circles on `#111`.
"""

import math
import struct
import zlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Literal, cast, get_args
from xml.sax.saxutils import escape

from led_zone_notation.colors.convert import hsbk_to_rgbf
from led_zone_notation.colors.inputs import ColorOptions
from led_zone_notation.colors.types import HSBK, ReadColor, ReadMode, RGBf
from led_zone_notation.dimensions import Layout
from led_zone_notation.output import ColorMode, Zones, check_choice
from led_zone_notation.preview.text import (
    check_choices,
    prepare_zones,
    preview_zones,
)

ImageType = Literal["svg", "png"]

_CELL: Final = 20  # px for one LED
_PAD: Final = 10  # px around everything
_DOT: Final = 6.0  # dot radius, 0.3 of a cell
_GLOW: Final = 8.4  # glow radius, 0.42 of a cell
_BLUR: Final = 3
_CAPTION_ROOM: Final = 16  # px under a row for its caption
_CAPTION_SIZE: Final = 11
_LEGEND_SIZE: Final = 12
_LEGEND_LINE: Final = 18
_ROW_GAP: Final = 8  # between rings
_CHAR_WIDTH: Final = 0.62  # of the font size, with room to spare for fallbacks
_BACKGROUND: Final = (0x11, 0x11, 0x11)
_FONT: Final = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"
_PNG_SCALE: Final = 2
_PNG_MAX_PIXELS: Final = 16_777_216  # 4096 x 4096


@dataclass(frozen=True, slots=True)
class _Dot:
    x: float
    y: float
    zone: int  # row-major index


@dataclass(frozen=True, slots=True)
class _Caption:
    x: float  # the center
    y: float  # the baseline
    row: int
    start: int
    stop: int


@dataclass(frozen=True, slots=True)
class _Geometry:
    width: float  # of the content, without padding
    bottom: float  # where the content ends, with the top padding
    dots: tuple[_Dot, ...]
    captions: tuple[_Caption, ...]


def _ring_radius(count: int) -> float:
    """Return the radius at which neighboring dots are one cell apart."""
    return 0.0 if count < 2 else _CELL / (2 * math.sin(math.pi / count))


def _text_width(text: str, size: int) -> float:
    return len(text) * size * _CHAR_WIDTH


def _geometry(width: int, height: int, layout: Layout, *, captions: bool) -> _Geometry:
    """Place the dots, and a caption for each row if `captions` is set.

    A linear row is a line of dots with a caption under each one. A loop row
    is a ring that starts at the top and runs clockwise, with the whole row
    as one caption under it.
    """
    dots: list[_Dot] = []
    notes: list[_Caption] = []
    room = _CAPTION_ROOM if captions else 0
    ring = layout == "loop"
    radius = _ring_radius(width)
    if ring:
        block = max(2 * radius + _CELL, _text_width("x" * width, _CAPTION_SIZE))
        block_height = 2 * radius + _CELL
    else:
        block = float(width * _CELL)
        block_height = float(_CELL)
    top = float(_PAD)
    for row in range(height):
        base = row * width
        if ring:
            cx, cy = _PAD + block / 2, top + radius + _CELL / 2
            for i in range(width):
                angle = 2 * math.pi * i / width - math.pi / 2
                dots.append(
                    _Dot(
                        cx + radius * math.cos(angle),
                        cy + radius * math.sin(angle),
                        base + i,
                    )
                )
            if captions:
                y = top + block_height + _CAPTION_SIZE
                notes.append(_Caption(cx, y, row, 0, width))
        else:
            for i in range(width):
                x = _PAD + (i + 0.5) * _CELL
                dots.append(_Dot(x, top + _CELL / 2, base + i))
                if captions:
                    y = top + _CELL + _CAPTION_SIZE
                    notes.append(_Caption(x, y, row, i, i + 1))
        top += block_height + room + (_ROW_GAP if ring else 0)
    bottom = top - (_ROW_GAP if ring else 0)
    return _Geometry(block, bottom, tuple(dots), tuple(notes))


def _rgbf(c: ReadColor, rgb_white_kelvin: int) -> RGBf:
    return hsbk_to_rgbf(c, rgb_white_kelvin) if isinstance(c, HSBK) else c


def _channels(c: RGBf) -> tuple[int, int, int]:
    return (
        min(255, max(0, round(c.red))),
        min(255, max(0, round(c.green))),
        min(255, max(0, round(c.blue))),
    )


def _hex(c: RGBf) -> str:
    return "#{:02x}{:02x}{:02x}".format(*_channels(c))


def _number(value: object) -> str:
    if isinstance(value, float):
        value = round(value, 4)
        if value == int(value):
            value = int(value)
    return str(value)


def _legend_value(value: object) -> str:
    """Write a palette value as the YAML a person would type."""
    if isinstance(value, str):  # "#rrggbb"
        return str([int(value[i : i + 2], 16) for i in (1, 3, 5)])
    fields = cast("Mapping[str, object]", value)  # an HSBK or xy mapping
    return "{" + ", ".join(f"{k}: {_number(v)}" for k, v in fields.items()) + "}"


def _legend(palette: Mapping[str, object]) -> list[tuple[str, str | None]]:
    """Return each legend line with the key it is for, `None` for the last."""
    lines: list[tuple[str, str | None]] = [
        (f"{key}: {_legend_value(value)}", key) for key, value in palette.items()
    ]
    lines.append(("? leave as is", None))
    return lines


def _svg(
    width: int,
    height: int,
    layout: Layout,
    colors: Sequence[RGBf | None],
    annotation: tuple[tuple[str, ...], Mapping[str, object]] | None,
) -> str:
    geo = _geometry(width, height, layout, captions=annotation is not None)
    inner = geo.width
    bottom = geo.bottom
    body: list[str] = []
    for dot in geo.dots:
        color = colors[dot.zone]
        x, y = f"{dot.x:.1f}", f"{dot.y:.1f}"
        if color is None:
            body.append(
                f'<circle cx="{x}" cy="{y}" r="{_DOT}" fill="url(#hatch)" '
                'stroke="#777" stroke-width="1"/>'
            )
            continue
        fill = _hex(color)
        body.append(
            f'<circle cx="{x}" cy="{y}" r="{_GLOW}" fill="{fill}" opacity="0.35" '
            'filter="url(#glow)"/>'
            f'<circle cx="{x}" cy="{y}" r="{_DOT}" fill="{fill}" '
            'stroke="#fff" stroke-opacity="0.15"/>'
        )
    if annotation is not None:
        pixels, palette = annotation
        for cap in geo.captions:
            text = escape(pixels[cap.row][cap.start : cap.stop])
            body.append(
                f'<text x="{cap.x:.1f}" y="{cap.y:.1f}" font-family="{_FONT}" '
                f'font-size="{_CAPTION_SIZE}" text-anchor="middle" '
                f'fill="#bbb">{text}</text>'
            )
        swatches = {
            key: colors[pixels[row].index(key) + row * width]
            for row in range(height)
            for key in palette
            if key in pixels[row]
        }
        y = bottom + 4
        for line, key in _legend(palette):
            cy = y + _LEGEND_LINE / 2
            inner = max(inner, 16 + _text_width(line, _LEGEND_SIZE))
            if key is None:
                body.append(
                    f'<circle cx="{_PAD + 5}" cy="{cy:.1f}" r="5" '
                    'fill="url(#hatch)" stroke="#777" stroke-width="1"/>'
                )
            else:
                body.append(
                    f'<circle cx="{_PAD + 5}" cy="{cy:.1f}" r="5" '
                    f'fill="{_hex(swatches[key] or RGBf(0, 0, 0))}" '
                    'stroke="#fff" stroke-opacity="0.15"/>'
                )
            body.append(
                f'<text x="{_PAD + 16}" y="{cy + 4:.1f}" font-family="{_FONT}" '
                f'font-size="{_LEGEND_SIZE}" fill="#ddd">{escape(line)}</text>'
            )
            y += _LEGEND_LINE
        bottom = y
    total_w = math.ceil(inner + 2 * _PAD)
    total_h = math.ceil(bottom + _PAD)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total_w}" '
        f'height="{total_h}" viewBox="0 0 {total_w} {total_h}">'
        '<defs><pattern id="hatch" width="6" height="6" '
        'patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<rect width="6" height="6" fill="#333"/>'
        '<line x1="3" y1="0" x2="3" y2="6" stroke="#888" stroke-width="2"/>'
        "</pattern>"
        '<filter id="glow" x="-50%" y="-50%" width="200%" height="200%">'
        f'<feGaussianBlur stdDeviation="{_BLUR}"/></filter></defs>'
        f'<rect width="{total_w}" height="{total_h}" rx="6" fill="#111"/>'
        + "".join(body)
        + "</svg>"
    )


def _chunk(kind: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(kind + data)
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)


def _png(
    width: int, height: int, layout: Layout, colors: Sequence[RGBf | None]
) -> bytes:
    """Draw plain anti-aliased circles: no glow, no text, hatching as stripes."""
    geo = _geometry(width, height, layout, captions=False)
    scale = _PNG_SCALE
    w = math.ceil((geo.width + 2 * _PAD) * scale)
    h = math.ceil((geo.bottom + _PAD) * scale)
    if w * h > _PNG_MAX_PIXELS:
        msg = (
            f"A {w} x {h} PNG is over the limit of {_PNG_MAX_PIXELS:,} pixels; "
            "use image='svg'."
        )
        raise ValueError(msg)
    pixels = bytearray(bytes(_BACKGROUND) * (w * h))
    radius = _DOT * scale
    for dot in geo.dots:
        color = colors[dot.zone]
        solid = None if color is None else _channels(color)
        cx, cy = dot.x * scale, dot.y * scale
        for py in range(math.floor(cy - radius - 1), math.ceil(cy + radius + 2)):
            for px in range(math.floor(cx - radius - 1), math.ceil(cx + radius + 2)):
                cover = min(
                    1.0,
                    max(0.0, radius + 0.5 - math.hypot(px + 0.5 - cx, py + 0.5 - cy)),
                )
                if cover == 0.0:
                    continue
                if solid is None:
                    stripe = 0x88 if ((px + py) // 3) % 2 else 0x33
                    paint = (stripe, stripe, stripe)
                else:
                    paint = solid
                at = (py * w + px) * 3
                for k in range(3):
                    pixels[at + k] = round(
                        pixels[at + k] * (1 - cover) + paint[k] * cover
                    )
    stride = w * 3
    raw = b"".join(
        b"\x00" + bytes(pixels[y * stride : (y + 1) * stride]) for y in range(h)
    )
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(raw, 9))
        + _chunk(b"IEND", b"")
    )


def check_render_choices(
    layout: object, color_mode: object, image: object, annotate: object
) -> None:
    """Raise `ValueError` for a render argument that isn't one of its choices."""
    check_choice("image", image, get_args(ImageType))
    check_choices(layout, color_mode)
    if annotate and image == "png":
        msg = "Annotated PNG is not supported yet; use image='svg'."
        raise ValueError(msg)


def render_image(
    zones: Zones | Sequence[object | None],
    *,
    dimensions: str | tuple[int, int] | None,
    layout: Layout,
    color_mode: ColorMode | None,
    image: ImageType,
    annotate: bool,
    read_mode: ReadMode,
    options: ColorOptions,
    notation_version: str,
) -> str | bytes:
    """Draw zones as an image. See `ZoneNotation.render`."""
    check_render_choices(layout, color_mode, image, annotate)
    width, height, flat = prepare_zones(
        zones, dimensions=dimensions, read_mode=read_mode, options=options
    )
    white = options.rgb_white_kelvin
    colors = [None if c is None else _rgbf(c, white) for c in flat]
    if image == "png":
        return _png(width, height, layout, colors)
    annotation = None
    if annotate:
        preview = preview_zones(
            width,
            height,
            flat,
            color_mode=color_mode,
            read_mode=read_mode,
            options=options,
            notation_version=notation_version,
        )
        annotation = (preview.pixels, preview.palette)
    return _svg(width, height, layout, colors, annotation)
