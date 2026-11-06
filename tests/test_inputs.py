"""Tests for color input parsing."""

from typing import Literal

import pytest

from led_zone_notation import HSBK, RGB, ColorError
from led_zone_notation.colors.convert import kelvin_white, rgbf_to_rgb, xy_to_rgbf
from led_zone_notation.colors.css import NAMED_COLORS
from led_zone_notation.colors.inputs import ColorOptions, parse_color
from led_zone_notation.colors.types import RGBf, Special, WorkingColor

O = ColorOptions()  # noqa: E741


def p(value: object, working: Literal["hsbk", "rgb"] = "rgb") -> WorkingColor | Special:
    return parse_color(value, working=working, options=O, field="palette", key="A")


def as_rgb(value: object) -> RGB:
    color = p(value)
    assert isinstance(color, RGBf)
    return rgbf_to_rgb(color)


def fail(value: object) -> ColorError:
    with pytest.raises(ColorError) as info:
        p(value)
    return info.value


def test_strings() -> None:
    assert p("#f80") == RGBf(255, 136, 0)
    assert p("#FF8000") == RGBf(255, 128, 0)
    assert p("rebeccapurple") == RGBf(102, 51, 153)
    assert p("RebeccaPurple") == RGBf(102, 51, 153)
    assert p("rgb(255 128 0)") == p("rgb(255, 128, 0)") == RGBf(255, 128, 0)
    assert p("RGB(255 128 0)") == RGBf(255, 128, 0)
    assert p("rgb(255.0 0 0)") == RGBf(255, 0, 0)
    assert as_rgb("hsl(30 100% 50%)") == RGB(255, 128, 0)
    hsl = p("hsl(30 100% 50%)")
    assert p("HSL(30, 100%, 50%)") == hsl
    assert p("turn_off") is Special.TURN_OFF
    assert p("use_current") is Special.USE_CURRENT


def test_hsl_extremes() -> None:
    assert p("hsl(0 0% 100%)") == RGBf(255, 255, 255)
    assert p("hsl(0 0% 0%)") == RGBf(0, 0, 0)
    assert p("hsl(360 100% 50%)") == RGBf(255, 0, 0)


def test_css_table() -> None:
    assert len(NAMED_COLORS) == 148
    assert NAMED_COLORS["gray"] == NAMED_COLORS["grey"] == (128, 128, 128)
    assert NAMED_COLORS["aliceblue"] == (240, 248, 255)
    assert NAMED_COLORS["yellowgreen"] == (154, 205, 50)
    for name, channels in NAMED_COLORS.items():
        assert name == name.lower()
        assert all(0 <= c <= 255 for c in channels)
        assert p(name) == RGBf(*channels)


def test_special_values_are_case_sensitive() -> None:
    assert fail("Turn_Off").code == "unknown_color"
    assert fail("USE_CURRENT").code == "unknown_color"


def test_hsbk_dict_defaults_and_passthrough() -> None:
    assert p({"hue": 120}, "hsbk") == HSBK(120, 0, 100, 3500)
    full = {"hue": 30, "saturation": 100, "brightness": 60, "kelvin": 3500}
    assert p(full, "hsbk") == HSBK(30, 100, 60, 3500)
    assert p({"kelvin": 2700, "brightness": 50}, "hsbk") == HSBK(0, 0, 50, 2700)
    assert p({"brightness": 50}, "hsbk") == HSBK(0, 0, 50, 3500)
    assert p({"kelvin": 3500.0}, "hsbk") == HSBK(0, 0, 100, 3500)
    assert p({"mireds": 370}, "hsbk") == HSBK(0, 0, 100, 2703)
    assert p({"mireds": 500, "brightness": 20}, "hsbk") == HSBK(0, 0, 20, 2000)


def test_hsbk_dict_into_rgb() -> None:
    assert as_rgb({"hue": 0, "saturation": 100}) == RGB(255, 0, 0)


def test_hsv() -> None:
    assert p({"hue": 120, "saturation": 100, "value": 50}, "hsbk") == HSBK(
        120, 100, 50, 6500
    )
    assert as_rgb({"hue": 0, "saturation": 100, "value": 100}) == RGB(255, 0, 0)


def test_lists_and_rgb_family() -> None:
    assert p([255, 0, 0], "hsbk") == HSBK(0.0, 100.0, 100.0, 6500)
    assert p((255, 0, 0)) == RGBf(255, 0, 0)
    assert p({"red": 1, "green": 2, "blue": 3}) == RGBf(1, 2, 3)
    white = p({"red": 0, "green": 0, "blue": 0, "white": 255})
    assert white == RGBf(*(255 * c for c in kelvin_white(4000, 6500)))
    assert p([0, 0, 0, 255]) == white
    warm = p({"red": 0, "green": 0, "blue": 0, "cold_white": 255, "warm_white": 255})
    cold_w = kelvin_white(6500, 6500)
    warm_w = kelvin_white(2700, 6500)
    total = tuple(255 * (c + w) for c, w in zip(cold_w, warm_w, strict=True))
    factor = 255 / max(total)
    assert warm == RGBf(*(t * factor for t in total))
    assert p([0, 0, 0, 255, 255]) == warm


def test_cie() -> None:
    full = xy_to_rgbf(0.3, 0.3)
    assert p({"x": 0.3, "y": 0.3}) == full
    half = p({"x": 0.3, "y": 0.3, "brightness": 50})
    assert half == pytest.approx(RGBf(full.red / 2, full.green / 2, full.blue / 2))


def test_options_change_white_kelvins() -> None:
    options = ColorOptions(white_kelvin=6500, rgb_white_kelvin=6500)
    got = parse_color(
        [0, 0, 0, 255], working="rgb", options=options, field="colors", index=2
    )
    assert got == RGBf(255, 255, 255)


def test_home_assistant_keys() -> None:
    assert p({"rgb_color": [255, 0, 0], "brightness": 128}) == RGBf(128, 0, 0)
    assert p({"rgb_color": [200, 0, 0], "brightness_pct": 50}) == RGBf(100, 0, 0)
    hs = {"hs_color": [240, 100], "color_temp_kelvin": 2700, "brightness_pct": 50}
    assert p(hs, "hsbk") == HSBK(240, 100, 50, 2700)
    assert p({"hs_color": [240, 100]}, "hsbk") == HSBK(240, 100, 100, 3500)
    assert p({"hs_color": (240, 100), "brightness": 255}, "hsbk") == HSBK(
        240, 100, 100, 3500
    )
    assert p({"color_temp_kelvin": 2700}, "hsbk") == HSBK(0, 0, 100, 2700)
    assert p({"color_temp_kelvin": 2700, "brightness": 51}, "hsbk") == HSBK(
        0, 0, 20, 2700
    )
    assert p({"color_name": "red"}) == RGBf(255, 0, 0)
    assert p({"color_name": "Red", "brightness_pct": 100}) == RGBf(255, 0, 0)
    full = xy_to_rgbf(0.3, 0.3)
    assert p({"xy_color": [0.3, 0.3]}) == full
    assert p({"xy_color": [0.3, 0.3], "brightness_pct": 50}) == pytest.approx(
        RGBf(full.red / 2, full.green / 2, full.blue / 2)
    )
    assert p({"rgbw_color": [0, 0, 0, 255]}) == p([0, 0, 0, 255])
    assert p({"rgbww_color": [0, 0, 0, 255, 0], "brightness": 255}) == p(
        [0, 0, 0, 255, 0]
    )


def test_hsbk_native_into_rgb_and_back() -> None:
    assert p({"hue": 240, "saturation": 100, "brightness": 50}) == pytest.approx(
        RGBf(0, 0, 127.5)
    )
    got = p("#ff0000", "hsbk")
    assert got == HSBK(0.0, 100.0, 100.0, 6500)


def test_error_location_uses_index_as_column() -> None:
    with pytest.raises(ColorError) as info:
        parse_color("sparkly", working="rgb", options=O, field="colors", index=4)
    assert info.value.column == 4 and info.value.field == "colors"
    assert info.value.key is None


@pytest.mark.parametrize(
    ("value", "code"),
    [
        ("#ff8000c0", "invalid_color"),
        ("#ggg", "invalid_color"),
        ("#", "invalid_color"),
        ("sparkly", "unknown_color"),
        ("", "unknown_color"),
        ("rgb(1 2)", "invalid_color"),
        ("rgb(1, 2 3)", "invalid_color"),
        ("rgb(1 2 3", "invalid_color"),
        ("rgb(a b c)", "invalid_color"),
        ("rgb(1.5 2 3)", "invalid_color"),
        ("rgb(1% 2% 3%)", "invalid_color"),
        ("rgb(256 0 0)", "out_of_range"),
        ("rgb(-1 0 0)", "out_of_range"),
        ("hsl(30 100 50)", "invalid_color"),
        ("hsl(30 100% 50%", "invalid_color"),
        ("hsl(30 100%% 50%)", "invalid_color"),
        ({"hue": 10**400}, "out_of_range"),
        ([10**400, 0, 0], "out_of_range"),
        ({"hs_color": "x", "brightness": 300}, "invalid_color"),
        ({"rgb_color": "x", "brightness": 300}, "invalid_color"),
        (
            {"hs_color": [1, 2], "color_temp_kelvin": 5, "brightness": 300},
            "out_of_range",
        ),
        ({"hs_color": "x", "color_temp_kelvin": 5}, "invalid_color"),
        ("hsl(30 100%)", "invalid_color"),
        ("hsl(361 100% 50%)", "out_of_range"),
        ("hsl(30 101% 50%)", "out_of_range"),
        ([0.3, 0.6], "ambiguous_color"),
        ([], "ambiguous_color"),
        ([1, 2, 3, 4, 5, 6], "ambiguous_color"),
        ({"hue": 1, "red": 2}, "ambiguous_color"),
        ({"hue": 1, "mireds": 300}, "ambiguous_color"),
        ({"kelvin": 3500, "mireds": 300}, "ambiguous_color"),
        ({"glow": 1}, "invalid_color"),
        ({}, "invalid_color"),
        ({1: 2}, "invalid_color"),
        ({"red": 1, "green": 2}, "invalid_color"),
        ({"red": 1, "green": 2, "blue": 3, "cold_white": 4}, "invalid_color"),
        ({"x": 0.3}, "invalid_color"),
        ({"brightness_pct": 50}, "invalid_color"),
        ({"hue": 361}, "out_of_range"),
        ({"hue": float("nan")}, "out_of_range"),
        ({"saturation": float("inf")}, "out_of_range"),
        ({"hue": "120"}, "invalid_color"),
        ({"hue": True}, "invalid_color"),
        ({"saturation": None}, "invalid_color"),
        ({"kelvin": 3500.5}, "invalid_color"),
        ({"kelvin": 999}, "out_of_range"),
        ({"kelvin": 10001}, "out_of_range"),
        ({"mireds": 99}, "out_of_range"),
        ({"red": 1.5, "green": 0, "blue": 0}, "invalid_color"),
        ({"x": 1.1, "y": 0.3}, "out_of_range"),
        ([256, 0, 0], "out_of_range"),
        ([-1, 0, 0], "out_of_range"),
        ([1, 2, "3"], "invalid_color"),
        (None, "invalid_color"),
        (True, "invalid_color"),
        (5, "invalid_color"),
        (b"red", "invalid_color"),
        (
            {"rgb_color": [1, 2, 3], "brightness": 1, "brightness_pct": 1},
            "conflicting_brightness",
        ),
        ({"rgb_color": [1, 2, 3], "xy_color": [0.3, 0.3]}, "ambiguous_color"),
        ({"hs_color": [1, 2], "rgb_color": [1, 2, 3]}, "ambiguous_color"),
        ({"color_temp_kelvin": 3000, "color_name": "red"}, "ambiguous_color"),
        ({"rgb_color": [1, 2]}, "invalid_color"),
        ({"rgb_color": "red"}, "invalid_color"),
        ({"hs_color": [1, 2, 3]}, "invalid_color"),
        ({"xy_color": [0.3]}, "invalid_color"),
        ({"xy_color": [0.3, 1.5]}, "out_of_range"),
        ({"rgb_color": [1, 2, 300]}, "out_of_range"),
        ({"rgb_color": [1, 2, 3], "brightness": 256}, "out_of_range"),
        ({"rgb_color": [1, 2, 3], "brightness_pct": 101}, "out_of_range"),
        ({"color_name": "sparkly"}, "unknown_color"),
        ({"color_name": 5}, "invalid_color"),
        ({"color_temp_kelvin": 500}, "out_of_range"),
        ("hsl(\u0663 100% 50%)", "invalid_color"),  # an Arabic-Indic three
        ("rgb(\u0661 2 3)", "invalid_color"),
        ("rgb(1e2 0 0)", "invalid_color"),
        ("rgb(1_0 0 0)", "invalid_color"),
        ("rgb(1\u00a02\u00a03)", "invalid_color"),  # no-break spaces
        ("blac\u212a", "unknown_color"),  # the kelvin sign isn't k
        ({"color_name": "blac\u212a"}, "unknown_color"),
        ({"kelvin": 999.5}, "out_of_range"),  # range before wholeness
        ({"hue": 10**5000}, "out_of_range"),
        ([[[[0]]]], "ambiguous_color"),
    ],
)
def test_errors_name_the_problem(value: object, code: str) -> None:
    error = fail(value)
    assert error.code == code
    assert error.field == "palette" and error.key == "A"


def test_error_placeholders() -> None:
    assert fail({"hue": 361}).placeholders == {
        "component": "hue",
        "value": "361",
        "min": "0",
        "max": "360",
    }
    assert fail({"hue": "x"}).placeholders["component"] == "hue"
    assert fail("sparkly").placeholders == {"value": "sparkly"}
    assert fail([1, 2]).placeholders == {"value": "[1, 2]"}
    assert fail(None).placeholders == {"value": "None", "component": ""}
    assert fail({"rgb_color": [1, 2, 300]}).placeholders["component"] == "blue"


def test_ascii_only_strings_still_fold_case() -> None:
    assert p("BLACK") == p("black") == RGBf(0, 0, 0)
    assert p("rgb(\t1 , 2 ,3 )") == RGBf(1, 2, 3)


@pytest.mark.parametrize(
    ("value", "component"),
    [
        ({"hue": 400, "saturation": "x"}, "hue"),
        ({"saturation": "x", "hue": 400}, "hue"),  # the form's order, not the dict's
        ({"brightness": 300, "hs_color": [400, 0]}, "hue"),
        ({"rgb_color": [1, 2, 300], "brightness": 999}, "blue"),
    ],
)
def test_first_bad_value_in_form_order_wins(value: object, component: str) -> None:
    assert fail(value).placeholders["component"] == component


def test_hsbk_defaults_are_floats() -> None:
    color = p({"kelvin": 2700}, "hsbk")
    assert isinstance(color, HSBK)
    assert all(
        type(v) is float for v in (color.hue, color.saturation, color.brightness)
    )
    assert type(color.kelvin) is int
    white = p({"mireds": 250}, "hsbk")
    assert isinstance(white, HSBK)
    assert type(white.hue) is float and type(white.saturation) is float


def test_huge_and_deep_values_give_short_errors() -> None:
    deep: list[object] = []
    inner = deep
    for _ in range(2000):
        child: list[object] = []
        inner.append(child)
        inner = child
    for value in ([deep, 0, 0], [deep], {"rgb_color": deep}, "x" * 5000):
        error = fail(value)
        assert len(str(error)) < 150
        assert all(len(v) <= 60 for v in error.placeholders.values())
    assert len(fail({"hue": 10**5000}).placeholders["value"]) <= 60
