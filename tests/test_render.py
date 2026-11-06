"""Image previews: SVG and PNG."""

import re
import struct
import subprocess
import sys
import time
import tracemalloc
import zlib
from typing import Any
from xml.etree import ElementTree as ET

import pytest

from led_zone_notation import ZoneNotation
from led_zone_notation.preview import image, text

zn = ZoneNotation("hsbk")
colors = ["red", None, "blue"]
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _tag(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _decode_png(data: bytes) -> tuple[int, int, list[bytes]]:
    """Read a PNG written by the library: check every CRC, return its rows."""
    assert data[:8] == PNG_SIGNATURE
    at, header, idat, kinds = 8, b"", b"", []
    while at < len(data):
        (length,) = struct.unpack(">I", data[at : at + 4])
        kind = data[at + 4 : at + 8]
        body = data[at + 8 : at + 8 + length]
        (crc,) = struct.unpack(">I", data[at + 8 + length : at + 12 + length])
        assert crc == zlib.crc32(kind + body)
        kinds.append(kind)
        if kind == b"IHDR":
            header = body
        elif kind == b"IDAT":
            idat += body
        at += 12 + length
    assert kinds[0] == b"IHDR" and kinds[-1] == b"IEND"
    width, height, depth, color, *_ = struct.unpack(">IIBBBBB", header)
    assert (depth, color) == (8, 2)
    raw = zlib.decompress(idat)
    stride = 1 + width * 3
    assert len(raw) == stride * height
    rows = [raw[y * stride : (y + 1) * stride] for y in range(height)]
    assert all(row[0] == 0 for row in rows)
    return width, height, [row[1:] for row in rows]


def _pixel(rows: list[bytes], x: int, y: int) -> tuple[int, int, int]:
    return tuple(rows[y][x * 3 : x * 3 + 3])  # type: ignore[return-value]


def test_svg_plain_and_annotated() -> None:
    svg = zn.render(colors, dimensions="3x1")
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg") and svg.count("<circle") >= 2 and "hatch" in svg
    assert "<text" not in svg and 'fill="#111"' in svg
    assert svg.count('fill="url(#hatch)"') == 1
    assert zn.render(["red", "blue"], dimensions="2x1").count("url(#hatch)") == 0
    ann = zn.render(colors, dimensions="3x1", annotate=True, color_mode="rgb")
    captions = [t.text for t in ET.fromstring(ann).iter() if t.tag.endswith("text")]
    assert captions[:3] == ["R", "?", "B"]
    assert "R: [255, 0, 0]" in ann and "? leave as is" in ann


def test_legend_in_each_color_mode() -> None:
    hsbk = zn.render(["red"], dimensions="1x1", annotate=True)
    assert "R: {hue: 0, saturation: 100, brightness: 100, kelvin: 6500}" in hsbk
    xy = zn.render(["red"], dimensions="1x1", annotate=True, color_mode="xy")
    assert re.search(r"R: \{x: 0\.7006, y: 0\.2993, brightness: 100\}", xy)


def test_annotation_matches_the_text_preview() -> None:
    zones = ["red"] * 4 + [None] * 2 + ["blue"] * 2
    preview = zn.describe(zones, dimensions="8x1", color_mode="rgb")
    svg = zn.render(zones, dimensions="8x1", annotate=True, color_mode="rgb")
    texts = [t.text for t in ET.fromstring(svg).iter() if _tag(t) == "text"]
    assert "".join(t or "" for t in texts[:8]) == preview.pixels[0]
    for key, value in preview.palette.items():
        assert any(t and t.startswith(f"{key}: ") for t in texts[8:]), value


def test_loop_is_a_ring() -> None:
    svg = zn.render(["red"] * 8, dimensions="8x1", layout="loop")
    circles = [c for c in ET.fromstring(svg).iter() if _tag(c) == "circle"]
    dots = [c for c in circles if c.get("r") == "6.0"]
    xs = {round(float(c.get("cx", 0)), 1) for c in dots}
    ys = {round(float(c.get("cy", 0)), 1) for c in dots}
    assert len(xs) > 2 and len(ys) > 2
    # Starts at the top and runs clockwise.
    first, second = dots[0], dots[1]
    assert float(first.get("cx", 0)) == pytest.approx(
        sum(float(c.get("cx", 0)) for c in dots) / 8, abs=0.1
    )
    assert float(first.get("cy", 0)) < min(float(c.get("cy", 0)) for c in dots[1:])
    assert float(second.get("cx", 0)) > float(first.get("cx", 0))


def test_loop_caption_is_one_text_under_the_ring() -> None:
    svg = zn.render(["red"] * 8, dimensions="8x1", layout="loop", annotate=True)
    root = ET.fromstring(svg)
    texts = [t for t in root.iter() if _tag(t) == "text"]
    assert texts[0].text == "R-------"
    dots = [c for c in root.iter() if _tag(c) == "circle" and c.get("r") == "6.0"]
    lowest = max(float(c.get("cy", 0)) for c in dots)
    assert float(texts[0].get("y", 0)) > lowest + 6


def test_every_rows_ring_has_its_own_caption() -> None:
    svg = zn.render(["red"] * 12, dimensions="4x3", layout="loop", annotate=True)
    texts = [t.text for t in ET.fromstring(svg).iter() if _tag(t) == "text"]
    assert texts[:3] == ["R---", "R---", "R---"]


def test_single_zone_ring() -> None:
    svg = zn.render(["red"], dimensions="1x1", layout="loop")
    assert ET.fromstring(svg).tag.endswith("svg")


def test_legend_text_is_escaped(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(image, "_legend", lambda _: [("a<b&c", None)])
    svg = zn.render(["red"], dimensions="1x1", annotate=True)
    assert "a&lt;b&amp;c" in svg and "a<b" not in svg
    ET.fromstring(svg)


def test_huge_png_is_refused_before_allocating() -> None:
    # A 1000-zone ring would need a 13680 x 12813 PNG, a buffer of about
    # 500 MB. Check memory, not wall-clock time, so slow runners don't flake.
    tracemalloc.start()
    try:
        with pytest.raises(ValueError, match=r"16,777,216.*image='svg'"):
            zn.render(["red"] * 1000, dimensions="1000x1", layout="loop", image="png")
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 50_000_000


def test_png_decodes() -> None:
    data = zn.render(colors, dimensions="3x1", image="png")
    assert data[:8] == PNG_SIGNATURE and b"IHDR" in data and b"IEND" in data
    width, height = struct.unpack(">II", data[16:24])
    assert width > 0 and height > 0
    w, h, rows = _decode_png(data)
    assert (w, h) == (width, height) and len(rows) == h
    assert _pixel(rows, 0, 0) == (0x11, 0x11, 0x11)
    assert _pixel(rows, 40, h // 2) == (255, 0, 0)  # center of the first dot
    assert _pixel(rows, 120, h // 2) == (0, 0, 255)  # the third
    hatched = {_pixel(rows, x, h // 2) for x in range(74, 86)}
    assert hatched & {(0x33,) * 3, (0x88,) * 3}  # the middle dot is hatched


def test_png_loop_and_matrix() -> None:
    _decode_png(zn.render(["red"] * 8, dimensions="8x1", layout="loop", image="png"))
    _decode_png(zn.render(["blue"] * 6, dimensions="3x2", image="png"))


def test_annotated_png_not_supported() -> None:
    with pytest.raises(ValueError, match="Annotated PNG is not supported yet"):
        zn.render(colors, dimensions="3x1", image="png", annotate=True)  # type: ignore[call-overload]


@pytest.mark.parametrize(
    ("kwargs", "name"),
    [
        ({"image": "gif"}, "image"),
        ({"layout": "ring"}, "layout"),
        ({"color_mode": "lab"}, "color_mode"),
    ],
)
def test_bad_choices_are_value_errors(kwargs: dict[str, str], name: str) -> None:
    with pytest.raises(ValueError, match=name):
        zn.render(colors, dimensions="3x1", **kwargs)  # type: ignore[call-overload]


def test_wrong_zone_count() -> None:
    with pytest.raises(Exception, match="3 zones"):
        zn.render(colors, dimensions="4x1")


def test_pattern_render() -> None:
    pattern = zn.parse({"pixels": ["R~~~B"], "palette": {"R": "red", "B": "blue"}})
    svg = pattern.render(dimensions="5x1", annotate=True, color_mode="rgb")
    assert "R: [255, 0, 0]" in svg and "B: [0, 0, 255]" in svg
    texts = [t.text for t in ET.fromstring(svg).iter() if _tag(t) == "text"]
    assert "".join(t or "" for t in texts[:5]) == "R~~~B"
    _decode_png(pattern.render(dimensions="5x1", image="png"))


def test_zones_object_is_accepted() -> None:
    pattern = zn.parse({"pixels": ["RB"], "palette": {"R": "red", "B": "blue"}})
    zones = pattern.output(dimensions="2x1")
    assert zn.render(zones, dimensions="2x1") == pattern.render(dimensions="2x1")


def test_rgb_zone_notation_renders() -> None:
    svg = ZoneNotation("rgb").render(["red", "lime"], dimensions="2x1", annotate=True)
    assert "R: " in svg and "G: " in svg


def test_large_inputs_render_quickly() -> None:
    started = time.monotonic()
    fade = [
        {"hue": i * 360 / 82, "saturation": 100, "brightness": 100} for i in range(82)
    ]
    ET.fromstring(zn.render(fade, dimensions="82x1", annotate=True))
    ET.fromstring(zn.render(["red"] * 128, dimensions="16x8", annotate=True))
    loop = zn.render(["blue"] * 120, dimensions="120x1", layout="loop", annotate=True)
    ET.fromstring(loop)
    _decode_png(
        zn.render(["blue"] * 120, dimensions="120x1", layout="loop", image="png")
    )
    assert time.monotonic() - started < 20


def test_import_in_a_fresh_process() -> None:
    result = subprocess.run(
        [sys.executable, "-c", "import led_zone_notation.preview.image"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def _circle_bounds(root: ET.Element) -> list[tuple[float, float, float, float]]:
    out = []
    for c in root.iter():
        if _tag(c) == "circle":
            x, y, r = (float(c.get(k, 0)) for k in ("cx", "cy", "r"))
            out.append((x - r, y - r, x + r, y + r))
    return out


def _check_geometry(svg: str) -> None:
    root = ET.fromstring(svg)
    box = [float(v) for v in str(root.get("viewBox")).split()]
    for x0, y0, x1, y1 in _circle_bounds(root):
        assert x0 >= 0 and y0 >= 0 and x1 <= box[2] and y1 <= box[3]
    spans = []
    for t in root.iter():
        if _tag(t) == "text":
            text = t.text or ""
            size = float(t.get("font-size", 11))
            x, y = float(t.get("x", 0)), float(t.get("y", 0))
            half = len(text) * size * 0.6 / 2
            left = x - half if t.get("text-anchor") == "middle" else x
            span = (left, y - size, left + 2 * half, y)
            assert span[0] >= 0 and span[1] >= 0
            assert span[2] <= box[2] and span[3] <= box[3]
            spans.append(span)
    for i, a in enumerate(spans):
        for b in spans[i + 1 :]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]


def test_geometry_of_annotated_svgs() -> None:
    _check_geometry(zn.render(["red"] * 16, dimensions="16x1", annotate=True))
    _check_geometry(zn.render(["red"] * 32, dimensions="8x4", annotate=True))
    _check_geometry(
        zn.render(["red"] * 8, dimensions="8x1", layout="loop", annotate=True)
    )
    _check_geometry(
        zn.render(["red"] * 82, dimensions="82x1", layout="loop", annotate=True)
    )
    _check_geometry(
        zn.render(["red"] * 3, dimensions="3x1", annotate=True, color_mode="xy")
    )


@pytest.mark.parametrize("count", [3, 8, 82, 120])
def test_ring_dots_do_not_overlap(count: int) -> None:
    svg = zn.render(["red"] * count, dimensions=f"{count}x1", layout="loop")
    dots = [
        (float(c.get("cx", 0)), float(c.get("cy", 0)))
        for c in ET.fromstring(svg).iter()
        if _tag(c) == "circle" and c.get("r") == "6.0"
    ]
    assert len(dots) == count
    nearest = min(
        ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
        for i, a in enumerate(dots)
        for b in dots[i + 1 :]
    )
    assert nearest >= 19.0  # a 20 px cell, less rounding to 0.1


def test_legend_does_not_overlap_the_dots_and_wide_values_fit() -> None:
    svg = zn.render(
        [{"hue": 359.123456, "saturation": 100, "brightness": 100, "kelvin": 3500}],
        dimensions="1x1",
        annotate=True,
    )
    root = ET.fromstring(svg)
    width = float(str(root.get("width")))
    legend = [
        t for t in root.iter() if _tag(t) == "text" and t.get("font-size") == "12"
    ]
    assert len(legend) == 2
    dot = next(c for c in root.iter() if _tag(c) == "circle" and c.get("r") == "6.0")
    assert float(legend[0].get("y", 0)) - 12 > float(dot.get("cy", 0)) + 6
    longest = max(len(t.text or "") for t in legend)
    assert 10 + 16 + longest * 12 * 0.6 + 10 <= width


def test_annotated_render_checks_and_converts_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    convert = text._to_read_color  # pyright: ignore[reportPrivateUsage]
    choice = text.check_choice

    def count_conversions(*args: Any) -> Any:
        calls.append("zone")
        return convert(*args)

    def count_choice(*args: Any) -> None:
        calls.append(f"choice {args[0]}")
        choice(*args)

    monkeypatch.setattr(text, "_to_read_color", count_conversions)
    monkeypatch.setattr(text, "check_choice", count_choice)
    monkeypatch.setattr(image, "check_choice", count_choice)
    zn.render(["red", None, "blue"], dimensions="3x1", annotate=True)
    assert sorted(calls) == [
        "choice color_mode",
        "choice image",
        "choice layout",
        "zone",
        "zone",
        "zone",
    ]


@pytest.mark.parametrize(
    ("kwargs", "word"),
    [
        ({"layout": "ring"}, "layout"),
        ({"color_mode": "lab"}, "color_mode"),
        ({"image": "bad"}, "image"),
        ({"image": "png", "annotate": True}, "PNG"),
    ],
)
def test_pattern_render_checks_its_choices_first(
    kwargs: dict[str, Any], word: str
) -> None:
    pattern = zn.parse({"colors": ["red"]})
    with pytest.raises(ValueError, match=word) as info:
        pattern.render(dimensions="0x1", **kwargs)
    assert type(info.value) is ValueError


@pytest.mark.parametrize(
    ("kwargs", "word"),
    [({"layout": "ring"}, "layout"), ({"color_mode": "lab"}, "color_mode")],
)
def test_pattern_describe_checks_its_choices_first(
    kwargs: dict[str, Any], word: str
) -> None:
    pattern = zn.parse({"colors": ["red"]})
    with pytest.raises(ValueError, match=word) as info:
        pattern.describe(dimensions="0x1", **kwargs)
    assert type(info.value) is ValueError
