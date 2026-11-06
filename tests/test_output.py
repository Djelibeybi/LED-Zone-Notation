"""Tests for output: `Zones`, `Pattern.output` and color mode conversion."""

import dataclasses
import json
import math
from typing import Any

import pytest

from led_zone_notation import HSBK, RGB, XY, NotationError, ZoneNotation, Zones

PALETTE: dict[str, Any] = {
    "R": {"hue": 0, "saturation": 100},
    "B": {"hue": 240, "saturation": 100},
}


def test_output_python_and_json() -> None:
    pat = ZoneNotation("hsbk").parse({"pixels": ["R~~B"], "palette": PALETTE})
    zones = pat.output(dimensions="4x1")
    assert zones.color_mode == "hsbk"
    assert [z.hue for z in zones.flat()] == [0, 320, 280, 240]
    rgb = pat.output(dimensions="4x1", color_mode="rgb")
    assert rgb.flat()[0] == RGB(255, 0, 0)
    text = pat.output(dimensions="4x1", color_mode="rgb", format="json")
    assert json.loads(text) == rgb.to_dict()
    assert json.loads(text)["rows"][0][0] == [255, 0, 0]
    assert json.loads(text)["notation_version"] == "1.0"
    assert text == json.dumps(rgb.to_dict())


def test_zones_fields_and_flat() -> None:
    pat = ZoneNotation("rgb").parse({"colors": ["red", "lime", "blue", "use_current"]})
    zones = pat.output(dimensions=(2, 2))
    assert (zones.width, zones.height) == (2, 2)
    assert zones.color_mode == "rgb"
    assert zones.rows == ((RGB(255, 0, 0), RGB(0, 255, 0)), (RGB(0, 0, 255), None))
    assert zones.flat() == (RGB(255, 0, 0), RGB(0, 255, 0), RGB(0, 0, 255), None)
    assert isinstance(zones, Zones)


def test_turn_off_and_keep_output() -> None:
    pat = ZoneNotation("rgb").parse({"colors": ["turn_off", "use_current"]})
    assert pat.output(dimensions="2x1", color_mode="hsbk").flat() == (
        HSBK(0, 0, 0, 3500),
        None,
    )
    assert pat.output(dimensions="2x1", color_mode="xy").flat()[0] == XY(
        0.3127, 0.3290, 0.0
    )
    assert json.loads(pat.output(dimensions="2x1", format="json"))["rows"] == [
        [[0, 0, 0], None]
    ]


def test_turn_off_json_shapes() -> None:
    pat = ZoneNotation("hsbk").parse({"colors": ["turn_off"]})
    xy = json.loads(pat.output(dimensions="1x1", color_mode="xy", format="json"))
    assert xy["rows"] == [[{"x": 0.3127, "y": 0.329, "brightness": 0.0}]]
    hsbk = pat.output(dimensions="1x1", format="python").to_dict()
    assert hsbk["rows"] == [
        [{"hue": 0, "saturation": 0, "brightness": 0, "kelvin": 3500}]
    ]


def test_hsbk_round_trip_is_exact() -> None:
    zn = ZoneNotation("hsbk")
    original = zn.parse(
        {
            "gradient": [
                {"hue": 10, "saturation": 90, "brightness": 40, "kelvin": 2700},
                "turn_off",
            ]
        }
    )
    zones = original.output(dimensions="7x1")
    flat = [c.to_dict() for c in zones.flat()]
    again = zn.parse({"colors": flat}).output(dimensions="7x1")
    assert again == zones


def test_unblended_turn_off_in_a_blend_with_turn_off_ends() -> None:
    pat = ZoneNotation("hsbk").parse({"pixels": ["O~~O"], "palette": {"O": "turn_off"}})
    zones = pat.output(dimensions="4x1", color_mode="rgb")
    assert zones.flat() == (RGB(0, 0, 0),) * 4


def test_turn_off_blend_dims_in_hsbk_and_goes_to_black_in_rgb() -> None:
    data = {"pixels": ["R~~O"], "palette": {"R": "red", "O": "turn_off"}}
    hsbk = ZoneNotation("hsbk").parse(data).output(dimensions="4x1")
    assert [z.brightness for z in hsbk.flat()] == pytest.approx(
        [100, 200 / 3, 100 / 3, 0], abs=1e-9
    )
    assert [z.hue for z in hsbk.flat()] == [0, 0, 0, 0]
    rgb = ZoneNotation("rgb").parse(data).output(dimensions="4x1")
    assert rgb.flat() == (
        RGB(255, 0, 0),
        RGB(170, 0, 0),
        RGB(85, 0, 0),
        RGB(0, 0, 0),
    )


def test_output_defaults_to_the_pattern_color_mode() -> None:
    assert (
        ZoneNotation("rgb")
        .parse({"colors": ["red"]})
        .output(dimensions="1x1")
        .color_mode
        == "rgb"
    )
    assert (
        ZoneNotation("hsbk")
        .parse({"colors": ["red"]})
        .output(dimensions="1x1")
        .color_mode
        == "hsbk"
    )


def test_rgb_to_hsbk_uses_rgb_white_kelvin_option() -> None:
    pat = ZoneNotation("rgb", rgb_white_kelvin=5000).parse({"colors": ["#ff0000"]})
    assert pat.output(dimensions="1x1", color_mode="hsbk").flat() == (
        HSBK(0, 100, 100, 5000),
    )


def test_loop_layout_is_passed_through() -> None:
    pat = ZoneNotation("rgb").parse({"gradient": ["red", "lime"]})
    linear = pat.output(dimensions="4x1")
    loop = pat.output(dimensions="4x1", layout="loop")
    assert linear != loop


def test_dimension_and_fit_errors_come_from_output() -> None:
    pat = ZoneNotation("rgb").parse({"colors": ["red"]})
    with pytest.raises(NotationError) as info:
        pat.output(dimensions="0x1")
    assert info.value.code == "invalid_dimensions"


@pytest.mark.parametrize(
    ("kwargs", "word"),
    [
        ({"layout": "ring"}, "layout"),
        ({"color_mode": "lab"}, "color_mode"),
        ({"format": "yaml"}, "format"),
    ],
)
def test_bad_choices_are_plain_value_errors(kwargs: dict[str, Any], word: str) -> None:
    pat = ZoneNotation("rgb").parse({"colors": ["red"]})
    with pytest.raises(ValueError, match=word) as info:
        pat.output(dimensions="1x1", **kwargs)
    assert type(info.value) is ValueError


@pytest.mark.parametrize(
    ("color", "x", "y"),
    [
        # Home Assistant's published color_RGB_to_xy_brightness values, 3 places.
        ("#ff0000", 0.701, 0.299),
        ("#0000ff", 0.136, 0.040),
        ("#ffffff", 0.323, 0.329),
    ],
)
def test_xy_output_matches_home_assistant_published_values(
    color: str, x: float, y: float
) -> None:
    pat = ZoneNotation("rgb").parse({"colors": [color]})
    (zone,) = pat.output(dimensions="1x1", color_mode="xy").flat()
    assert isinstance(zone, XY)
    assert (round(zone.x, 3), round(zone.y, 3)) == (x, y)
    assert zone.brightness == 100.0


def test_xy_input_matches_home_assistant_published_rgb() -> None:
    # Home Assistant's color_xy_to_RGB(0.35, 0.35) is (255, 243, 222), which it
    # truncates; here the channels are rounded, so each may be one higher.
    pat = ZoneNotation("rgb").parse({"colors": [{"x": 0.35, "y": 0.35}]})
    (zone,) = pat.output(dimensions="1x1").flat()
    assert isinstance(zone, RGB)
    assert all(abs(a - b) <= 1 for a, b in zip(zone.to_list(), (255, 243, 222)))


@pytest.mark.parametrize("y", [1e-12, 1e-300, 1e-320, 5e-324])
@pytest.mark.parametrize("form", ["dict", "xy_color"])
@pytest.mark.parametrize("color_mode", ["hsbk", "rgb", "xy"])
def test_tiny_xy_y_gives_finite_output(y: float, form: str, color_mode: str) -> None:
    color: dict[str, Any] = (
        {"x": 0.3, "y": y} if form == "dict" else {"xy_color": [0.3, y]}
    )
    pat = ZoneNotation("rgb").parse({"colors": [color]})
    zone = pat.output(dimensions="1x1", color_mode=color_mode).rows[0][0]
    values = [v for v in dataclasses.astuple(zone) if isinstance(v, (int, float))]
    assert values and all(math.isfinite(v) for v in values)
    # Every tiny y lands on the same floor as y == 0.
    zero = {"x": 0.3, "y": 0} if form == "dict" else {"xy_color": [0.3, 0]}
    floor = ZoneNotation("rgb").parse({"colors": [zero]})
    assert zone == floor.output(dimensions="1x1", color_mode=color_mode).rows[0][0]
