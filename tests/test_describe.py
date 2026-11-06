"""Tests for the text preview: `describe`, keys and merging."""

import random
import time
from typing import Any

import pytest

from led_zone_notation import (
    HSBK,
    ColorError,
    FitError,
    NotationError,
    Preview,
    ZoneNotation,
    ZoneNotationError,
    Zones,
)
from led_zone_notation.colors.convert import delta_e_2000, to_lab
from led_zone_notation.colors.types import RGBf
from led_zone_notation.preview import text
from led_zone_notation.preview.keys import assign_keys, color_initial

zn = ZoneNotation("hsbk")


def test_fade_and_run() -> None:
    zones = zn.parse(
        {"pixels": ["R~~~~~~~~~~~~~~B"], "palette": {"R": "red", "B": "blue"}}
    ).output(dimensions="16x1")
    prev = zn.describe(zones, dimensions="16x1", color_mode="rgb")
    assert prev.pixels == ("R~~~~~~~~~~~~~~B",)
    assert prev.palette == {"R": "#ff0000", "B": "#0000ff"}
    runs = zn.describe(["red"] * 4 + [None] * 2 + ["blue"] * 2, dimensions="8x1")
    assert runs.pixels == ("R---??B-",)


def test_keys_fall_back() -> None:
    assert assign_keys(["R", "R", "R", "G"]) == ["R", "r", "A", "G"]


def test_keys_skip_taken_fallbacks() -> None:
    assert assign_keys(["A", "R", "R", "R", "R"]) == ["A", "R", "r", "B", "C"]


def test_many_colors_merge_and_stay_single_characters() -> None:
    colors = [{"hue": h, "saturation": 100} for h in range(0, 360, 3)]
    prev = zn.describe(colors, dimensions="120x1")
    assert len(prev.palette) <= 62 and all(len(k) == 1 for k in prev.palette)
    assert len(prev.pixels[0]) == 120


def test_too_many_letter_colors_loosen_the_merge() -> None:
    # Hues in a jumbled order, so no fades or runs: 120 letter colors.
    colors = [{"hue": (i * 67 % 120) * 3, "saturation": 100} for i in range(120)]
    prev = zn.describe(colors, dimensions="120x1")
    assert 1 < len(prev.palette) <= 62
    assert all(k.isascii() and k.isalnum() and len(k) == 1 for k in prev.palette)
    row = prev.pixels[0]
    assert len(row) == 120 and set(row) <= set(prev.palette)
    back = zn.parse(prev.to_dict()).output(dimensions="120x1")
    assert len(back.flat()) == 120


def test_near_identical_colors_keep_their_own_keys_while_keys_suffice() -> None:
    near_red = {"hue": 0.5, "saturation": 100}
    prev = zn.describe(["red", "blue", near_red], dimensions="3x1")
    assert prev.pixels == ("RBr",)
    assert prev.palette["r"] == {
        "hue": 0.5,
        "saturation": 100,
        "brightness": 100,
        "kelvin": 3500,
    }


def test_run_compares_against_its_anchor(monkeypatch: pytest.MonkeyPatch) -> None:
    # With fades turned off, a slow ramp shows the run rule on its own. Each
    # step is well under ΔE 1 from the last, but the drift from the anchor
    # passes ΔE 1, so a new letter starts there.
    monkeypatch.setattr(text, "_fade_end", lambda *_: None)
    colors = [HSBK(200, 100, 100 - b, 3500) for b in range(12)]
    prev = zn.describe(colors, dimensions="12x1")
    row = prev.pixels[0]
    assert row.startswith("B-") and row != "B" + "-" * 11
    back = zn.parse(prev.to_dict()).output(dimensions="12x1").flat()
    for original, read in zip(colors, back, strict=True):
        assert isinstance(read, HSBK)
        assert delta_e_2000(to_lab(original, 6500), to_lab(read, 6500)) <= 1.0


def test_fade_can_start_after_a_run() -> None:
    zones = zn.parse(
        {"pixels": ["R---R~~~B"], "palette": {"R": "red", "B": "blue"}}
    ).output(dimensions="9x1")
    prev = zn.describe(zones, dimensions="9x1")
    assert prev.pixels == ("R---R~~~B",)
    assert list(prev.palette) == ["R", "B"]


def test_keep_and_use_current_are_question_marks() -> None:
    prev = zn.describe([None, "use_current", "red", None], dimensions="4x1")
    assert prev.pixels == ("??R?",)
    assert list(prev.palette) == ["R"]


def test_turn_off_is_black() -> None:
    prev = zn.describe(["turn_off", "red"], dimensions="2x1")
    assert prev.pixels == ("KR",)
    assert prev.palette["K"] == {
        "hue": 0,
        "saturation": 0,
        "brightness": 0,
        "kelvin": 3500,
    }
    rgb = ZoneNotation("rgb").describe(["turn_off"], dimensions="1x1")
    assert rgb.palette == {"K": "#000000"}


def test_rows_and_color_modes() -> None:
    prev = zn.describe(["red", "red", "blue", "blue"], dimensions="2x2")
    assert prev.pixels == ("R-", "B-")
    xy = zn.describe(["red"], dimensions=(1, 1), color_mode="xy")
    value: Any = xy.palette["R"]
    assert set(value) == {"x", "y", "brightness"}
    assert value["brightness"] == 100


def test_zones_in_another_color_mode() -> None:
    pattern = zn.parse({"pixels": ["RB"], "palette": {"R": "red", "B": "blue"}})
    rgb = pattern.output(dimensions="2x1", color_mode="rgb")
    xy = pattern.output(dimensions="2x1", color_mode="xy")
    assert zn.describe(rgb, dimensions="2x1").pixels == ("RB",)
    assert zn.describe(xy, dimensions="2x1").pixels == ("RB",)


def test_color_objects_are_accepted() -> None:
    colors = [HSBK(240, 100, 100, 3500), None]
    assert zn.describe(colors, dimensions="2x1").pixels == ("B?",)


def test_pattern_describe() -> None:
    pattern = zn.parse({"pixels": ["R~~B"], "palette": {"R": "red", "B": "blue"}})
    prev = pattern.describe(dimensions="4x1", layout="loop")
    assert prev.pixels == ("R~~B",)
    assert prev == zn.describe(pattern.output(dimensions="4x1"), dimensions="4x1")


def test_rgb_color_mode() -> None:
    zr = ZoneNotation("rgb")
    zones = zr.parse({"pixels": ["R~~B"], "palette": {"R": "red", "B": "blue"}})
    prev = zr.describe(zones.output(dimensions="4x1"), dimensions="4x1")
    assert prev.pixels == ("R~~B",)
    assert prev.palette == {"R": "#ff0000", "B": "#0000ff"}


def test_deterministic_and_versioned() -> None:
    colors = ["red", "#ff8000", None, "blue"]
    assert zn.describe(colors, dimensions="4x1") == zn.describe(
        colors, dimensions="4x1"
    )
    assert zn.describe(colors, dimensions="4x1").to_dict()["notation_version"] == "1.0"


def test_to_dict_and_version_from_zones() -> None:
    zones = zn.parse({"notation_version": "1.4", "colors": ["red"]}).output(
        dimensions="1x1"
    )
    prev = zn.describe(zones, dimensions="1x1", color_mode="rgb")
    assert isinstance(prev, Preview)
    assert prev.to_dict() == {
        "notation_version": "1.4",
        "pixels": ["R"],
        "palette": {"R": "#ff0000"},
    }


def test_errors() -> None:
    with pytest.raises(FitError) as fit:
        zn.describe(["red"], dimensions="2x1")
    assert fit.value.code == "wrong_color_count"
    assert fit.value.placeholders == {"expected": "2", "actual": "1"}
    with pytest.raises(NotationError) as dims:
        zn.describe(["red"], dimensions="0x1")
    assert dims.value.code == "invalid_dimensions"
    with pytest.raises(ColorError) as color:
        zn.describe(["red", "nope"], dimensions="2x1")
    assert (color.value.field, color.value.column) == ("colors", 1)
    with pytest.raises(ValueError, match="layout"):
        zn.describe(["red"], dimensions="1x1", layout="ring")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="color_mode"):
        zn.describe(["red"], dimensions="1x1", color_mode="hsv")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("color", "initial"),
    [
        (HSBK(0, 100, 4, 3500), "K"),
        (HSBK(0, 10, 100, 6500), "W"),
        (HSBK(0, 0, 100, 5000), "W"),
        (HSBK(0, 0, 100, 2700), "O"),
        (HSBK(350, 100, 100, 3500), "R"),
        (HSBK(14, 100, 100, 3500), "R"),
        (HSBK(15, 100, 100, 3500), "O"),
        (HSBK(45, 100, 100, 3500), "Y"),
        (HSBK(75, 100, 100, 3500), "G"),
        (HSBK(165, 100, 100, 3500), "C"),
        (HSBK(195, 100, 100, 3500), "B"),
        (HSBK(255, 100, 100, 3500), "P"),
        (HSBK(285, 100, 100, 3500), "M"),
        (HSBK(344, 100, 100, 3500), "M"),
        (RGBf(0, 0, 255), "B"),
        (RGBf(255, 204, 204), "R"),  # saturation 51/255 is exactly 20%
        (HSBK(0, 20, 100, 6500), "R"),  # the same color at rgb_white_kelvin
        (RGBf(255, 205, 205), "W"),
    ],
)
def test_color_initial(color: HSBK | RGBf, initial: str) -> None:
    assert color_initial(color, 6500) == initial


def test_a_plain_string_is_not_a_sequence_of_zones() -> None:
    with pytest.raises(ValueError, match="sequence"):
        zn.describe("red", dimensions="3x1")
    with pytest.raises(ValueError, match="sequence"):
        zn.render("red", dimensions="3x1")


@pytest.mark.parametrize(
    "zones",
    [b"red", bytearray(b"red"), 3, None, 1.5, HSBK(0, 100, 100, 3500), iter(["red"])],
    ids=["bytes", "bytearray", "int", "none", "float", "hsbk", "iterator"],
)
def test_zones_that_are_not_a_sequence(zones: Any) -> None:
    for call in (zn.describe, zn.render):
        with pytest.raises(ValueError, match="sequence of colors") as info:
            call(zones, dimensions="3x1")
        assert type(info.value) is ValueError
        assert f"not {type(zones).__name__};" in str(info.value)


@pytest.mark.parametrize(
    "dimensions",
    [(10**5000, 1), (1, 10**5000), (2**64, 1), "9" * 30 + "x1", "1x" + "9" * 30],
    ids=["huge-width", "huge-height", "past-index", "long-width", "long-height"],
)
@pytest.mark.parametrize("form", ["colors", "pixels"])
def test_huge_dimensions_are_invalid(dimensions: Any, form: str) -> None:
    source: dict[str, Any] = (
        {"colors": ["red"]}
        if form == "colors"
        else {"pixels": ["R"], "palette": {"R": "red"}}
    )
    pattern = zn.parse(source)
    zones = pattern.output(dimensions="1x1")
    calls = [
        lambda: pattern.output(dimensions=dimensions),
        lambda: pattern.describe(dimensions=dimensions),
        lambda: pattern.render(dimensions=dimensions),
        lambda: zn.describe(zones, dimensions=dimensions),
        lambda: zn.render(zones, dimensions=dimensions),
    ]
    for call in calls:
        with pytest.raises(NotationError) as info:
            call()
        assert info.value.code == "invalid_dimensions"
        assert len(str(info.value)) < 150


def test_a_zones_with_huge_dimensions_is_invalid() -> None:
    zones = zn.parse({"colors": ["red"]}).output(dimensions="1x1")
    bad = Zones(10**5000, 1, zones.color_mode, zones.rows, "1.0")
    with pytest.raises(NotationError) as info:
        zn.describe(bad)
    assert info.value.code == "invalid_dimensions"


def test_a_long_two_color_fade_is_one_fade() -> None:
    zones = zn.parse({"gradient": ["red", "blue"]}).output(dimensions="120x1")
    prev = zn.describe(zones, dimensions="120x1", color_mode="rgb")
    assert prev.pixels == ("R" + "~" * 118 + "B",)
    assert prev.palette == {"R": "#ff0000", "B": "#0000ff"}


def test_fade_search_stops_at_the_first_end_that_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # On a row with no fades, each start tries one end and stops, so the blend
    # checks grow with the width, not with its square.
    checks = 0
    once = text._Colors.distance_once  # pyright: ignore[reportPrivateUsage]

    def counted(self: Any, zone: Any, reference: Any) -> float:
        nonlocal checks
        checks += 1
        return once(self, zone, reference)

    monkeypatch.setattr(text._Colors, "distance_once", counted)  # pyright: ignore[reportPrivateUsage]
    rng = random.Random(3)
    zones = [f"#{rng.randrange(1 << 24):06x}" for _ in range(300)]
    zn.describe(zones, dimensions="300x1")
    assert checks < 3 * 300


def test_a_random_matrix_describes_quickly() -> None:
    rng = random.Random(7)
    zones = [f"#{rng.randrange(1 << 24):06x}" for _ in range(32 * 32)]
    started = time.monotonic()
    prev = zn.describe(zones, dimensions="32x32")
    assert time.monotonic() - started < 1.0
    assert len(prev.palette) <= 62


def test_zones_carry_their_own_dimensions() -> None:
    zones = zn.parse({"colors": ["red", "blue", "lime", "red"]}).output(
        dimensions="2x2"
    )
    assert zn.describe(zones) == zn.describe(zones, dimensions="2x2")
    assert zn.describe(zones, dimensions=(2, 2)).pixels == ("RB", "GR")
    assert zn.render(zones) == zn.render(zones, dimensions="2x2")


@pytest.mark.parametrize("dimensions", ["4x1", "1x4", (2, 1)])
def test_dimensions_must_match_a_zones(dimensions: Any) -> None:
    zones = zn.parse({"colors": ["red", "blue", "lime", "red"]}).output(
        dimensions="2x2"
    )
    with pytest.raises(ValueError, match="don't match") as info:
        zn.describe(zones, dimensions=dimensions)
    assert not isinstance(info.value, ZoneNotationError)
    with pytest.raises(ValueError, match="don't match"):
        zn.render(zones, dimensions=dimensions)


def test_bad_dimensions_with_a_zones_are_still_notation_errors() -> None:
    zones = zn.parse({"colors": ["red"]}).output(dimensions="1x1")
    with pytest.raises(NotationError):
        zn.describe(zones, dimensions="0x1")


def test_a_sequence_needs_dimensions() -> None:
    with pytest.raises(ValueError, match="dimensions is required"):
        zn.describe(["red"])
    with pytest.raises(ValueError, match="dimensions is required"):
        zn.render(["red"])


def test_preview_is_immutable_and_unhashable() -> None:
    prev = zn.describe(["red", None], dimensions="2x1")
    with pytest.raises(TypeError):
        prev.palette["R"] = "#000000"  # type: ignore[index]
    value: Any = prev.palette["R"]
    with pytest.raises(TypeError):
        value["hue"] = 120
    with pytest.raises(AttributeError):
        prev.pixels = ("B",)  # type: ignore[misc]
    with pytest.raises(TypeError):
        hash(prev)
    assert prev == zn.describe(["red", None], dimensions="2x1")
    plain = prev.to_dict()
    palette: Any = plain["palette"]
    assert type(palette) is dict and type(palette["R"]) is dict
    palette["R"]["hue"] = 120
    assert prev.palette["R"] != palette["R"]
    assert prev.to_dict() != plain


def test_preview_copies_what_it_is_given() -> None:
    color = {"hue": 0.0}
    given = {"R": color}
    prev = Preview("1.0", ("R",), given)
    given["B"] = "#0000ff"
    color["hue"] = 120.0
    assert dict(prev.palette) == {"R": {"hue": 0.0}}
