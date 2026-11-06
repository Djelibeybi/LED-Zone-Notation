"""Tests for request parsing, pixels rows and ZoneNotation.parse."""

from fractions import Fraction
from typing import Any

import pytest

import led_zone_notation
from led_zone_notation import (
    HSBK,
    ColorError,
    NotationError,
    Pattern,
    ZoneNotation,
    ZoneNotationError,
)
from led_zone_notation.colors.inputs import ColorOptions
from led_zone_notation.colors.types import RGBf, Special
from led_zone_notation.forms import (
    ColorsForm,
    GradientForm,
    PixelsForm,
    Segment,
    SegmentsForm,
)
from led_zone_notation.pixels import Gap, Keep, Letter, Star, tokenize_row

zn = ZoneNotation("rgb")
PAL = {"A": "#ff0000", "B": "#0000ff"}
RED, BLUE = RGBf(255, 0, 0), RGBf(0, 0, 255)


def fail(data: Any) -> ZoneNotationError:
    with pytest.raises(ZoneNotationError) as info:
        zn.parse(data)
    return info.value


def test_parses_each_form() -> None:
    assert isinstance(zn.parse({"pixels": ["A-B"], "palette": PAL})._form, PixelsForm)
    assert isinstance(zn.parse({"colors": ["#ff0000"]})._form, ColorsForm)
    assert isinstance(zn.parse({"gradient": ["red", "blue"]})._form, GradientForm)
    seg = zn.parse(
        {
            "segments": [
                {"start": 0, "end": 50, "hue": 30},
                {"start": 50, "end": 100, "color": "blue"},
            ]
        }
    )
    assert isinstance(seg._form, SegmentsForm)
    assert [s.start for s in seg._form.segments] == [Fraction(0), Fraction(50)]


def test_tokens() -> None:
    form = zn.parse({"pixels": ["A//B--?", "~A~~B"], "palette": PAL})._form
    assert isinstance(form, PixelsForm)
    assert form.rows[0] == (
        Letter(RED, 2, 0),
        Letter(BLUE, None, 3),
        Gap("-", 2, 4),
        Keep(6),
    )
    assert form.rows[1] == (
        Gap("~", 1, 0),
        Letter(RED, None, 1),
        Gap("~", 2, 2),
        Letter(BLUE, None, 4),
    )


@pytest.mark.parametrize(
    ("data", "code", "row", "column"),
    [
        ([], "invalid_request", None, None),
        ({}, "no_form", None, None),
        ({"colors": [], "gradient": []}, "multiple_forms", None, None),
        ({"pixels": ["A"]}, "pixels_without_palette", None, None),
        ({"pixels": ["A"], "palette": PAL, "sparkle": 1}, "unknown_field", None, None),
        (
            {"pixels": ["A"], "palette": PAL, "notation_version": "2.0"},
            "unsupported_notation_version",
            None,
            None,
        ),
        (
            {"pixels": ["A"], "palette": PAL, "notation_version": "v1"},
            "invalid_notation_version",
            None,
            None,
        ),
        ({"pixels": ["A"], "palette": {"-": "red"}}, "invalid_palette_key", None, None),
        (
            {"pixels": ["A"], "palette": {"🎃️": "orange"}},
            "invalid_palette_key",
            None,
            None,
        ),
        (
            {"pixels": ["A🎃️"], "palette": {**PAL, "🎃": "orange"}},
            "unknown_palette_key",
            0,
            2,
        ),
        ({"pixels": ["AXB"], "palette": PAL}, "unknown_palette_key", 0, 1),
        ({"pixels": [""], "palette": PAL}, "empty_row", 0, None),
        ({"pixels": ["?/"], "palette": PAL}, "slash_needs_letter", 0, 1),
        ({"pixels": ["A~-B"], "palette": PAL}, "dash_needs_zone", 0, 2),
        ({"pixels": ["A~?"], "palette": PAL}, "blend_beside_keep", 0, 1),
        ({"pixels": ["A*B"], "palette": PAL}, "star_not_last", 0, 1),
        ({"pixels": ["A-B*"], "palette": PAL}, "stretch_before_star", 0, 3),
        ({"gradient": []}, "empty_gradient", None, None),
        ({"gradient": ["red", "use_current"]}, "keep_in_gradient", None, 1),
        (
            {"segments": [{"start": 10, "end": 10, "color": "red"}]},
            "invalid_segment",
            None,
            0,
        ),
        (
            {"segments": [{"start": -1, "end": 10, "color": "red"}]},
            "invalid_segment",
            None,
            0,
        ),
        (
            {"segments": [{"start": float("nan"), "end": 10, "color": "red"}]},
            "invalid_segment",
            None,
            0,
        ),
    ],
)
def test_structural_errors(
    data: Any, code: str, row: int | None, column: int | None
) -> None:
    err = fail(data)
    assert (err.code, err.row, err.column) == (code, row, column)


def test_newer_minor_is_accepted_and_noted() -> None:
    pattern = zn.parse({"pixels": ["A"], "palette": PAL, "notation_version": "1.4"})
    assert pattern.notation_version == "1.4"
    with pytest.raises(
        NotationError, match="declares notation 1.4; this reader supports 1.0"
    ):
        zn.parse(
            {"pixels": ["A"], "palette": PAL, "notation_version": "1.4", "sparkle": 1}
        )


def test_default_version_and_palette_conversion() -> None:
    pat = ZoneNotation("hsbk").parse({"pixels": ["A"], "palette": {"A": [255, 0, 0]}})
    assert pat.notation_version == "1.0"
    assert isinstance(pat._form, PixelsForm)
    first = pat._form.rows[0][0]
    assert isinstance(first, Letter)
    assert first.color == HSBK(0.0, 100.0, 100.0, 6500)


# --- the package root ----------------------------------------------------------


def test_root_exports() -> None:
    assert led_zone_notation.ZoneNotation is ZoneNotation
    assert led_zone_notation.Pattern is Pattern
    assert {"ZoneNotation", "Pattern"} <= set(led_zone_notation.__all__)


# --- the reader's configuration ---------------------------------------------


def test_defaults() -> None:
    reader = ZoneNotation()
    assert reader.color_mode == "hsbk"
    assert reader.options == ColorOptions()


def test_repr() -> None:
    assert repr(ZoneNotation("rgb", white_kelvin=3000)) == (
        "ZoneNotation('rgb', options=ColorOptions(rgb_white_kelvin=6500, "
        "white_kelvin=3000, cold_white_kelvin=6500, warm_white_kelvin=2700))"
    )


def test_options_are_kept_on_the_pattern() -> None:
    reader = ZoneNotation(
        "rgb",
        rgb_white_kelvin=5000,
        white_kelvin=3000,
        cold_white_kelvin=7000,
        warm_white_kelvin=2000,
    )
    assert reader.options == ColorOptions(5000, 3000, 7000, 2000)
    pattern = reader.parse({"colors": ["red"]})
    assert pattern.color_mode == "rgb"
    assert pattern.options is reader.options


def test_pattern_is_frozen() -> None:
    pattern = zn.parse({"colors": ["red"]})
    with pytest.raises(AttributeError):
        pattern.color_mode = "hsbk"  # type: ignore[misc]
    with pytest.raises(AttributeError):
        pattern.options = ColorOptions()  # type: ignore[misc]
    with pytest.raises(AttributeError):
        pattern.options.white_kelvin = 3000  # type: ignore[misc]


def test_reader_is_read_only() -> None:
    reader = ZoneNotation("rgb")
    with pytest.raises(AttributeError):
        reader.color_mode = "hsbk"  # type: ignore[misc]
    with pytest.raises(AttributeError):
        reader.options = ColorOptions()  # type: ignore[misc]
    with pytest.raises(AttributeError):
        reader.options.rgb_white_kelvin = 5000  # type: ignore[misc]
    with pytest.raises(AttributeError):
        reader.sparkle = 1  # type: ignore[attr-defined]
    assert reader.color_mode == "rgb"


def test_color_options_is_public() -> None:
    assert led_zone_notation.ColorOptions is ColorOptions
    assert "ColorOptions" in led_zone_notation.__all__


@pytest.mark.parametrize("color_mode", ["xy", "HSBK", "", None])
def test_bad_color_mode(color_mode: Any) -> None:
    with pytest.raises(ValueError, match="color_mode") as info:
        ZoneNotation(color_mode)
    assert not isinstance(info.value, ZoneNotationError)


@pytest.mark.parametrize(
    ("option", "value"),
    [
        ("rgb_white_kelvin", 999),
        ("rgb_white_kelvin", 1903),
        ("rgb_white_kelvin", 10001),
        ("white_kelvin", 999),
        ("white_kelvin", 10001),
        ("cold_white_kelvin", 0),
        ("warm_white_kelvin", 20000),
        ("warm_white_kelvin", 2700.0),
        ("white_kelvin", True),
        ("cold_white_kelvin", "6500"),
    ],
)
def test_bad_options(option: str, value: Any) -> None:
    with pytest.raises(ValueError, match=option) as info:
        ZoneNotation("rgb", **{option: value})
    assert not isinstance(info.value, ZoneNotationError)


@pytest.mark.parametrize("option", ["rgb_white_kelvin", "white_kelvin"])
def test_a_huge_option_gives_a_short_message(option: str) -> None:
    with pytest.raises(ValueError, match=option) as info:
        ZoneNotation("rgb", **{option: 10**5000})
    assert not isinstance(info.value, ZoneNotationError)
    assert len(str(info.value)) < 150


@pytest.mark.parametrize(
    ("option", "value"),
    [
        ("rgb_white_kelvin", 1904),
        ("rgb_white_kelvin", 10000),
        ("white_kelvin", 1000),
        ("warm_white_kelvin", 10000),
    ],
)
def test_options_at_their_limits(option: str, value: int) -> None:
    assert getattr(ZoneNotation("rgb", **{option: value}).options, option) == value


# --- request structure -------------------------------------------------------


@pytest.mark.parametrize("data", [[], "pixels", None, 3, ("colors",)])
def test_non_mapping_request(data: Any) -> None:
    err = fail(data)
    assert isinstance(err, NotationError)
    assert (err.code, err.field) == ("invalid_request", None)
    assert "expected" in err.placeholders


def test_unknown_field_reports_the_first_in_key_order() -> None:
    err = fail({"zebra": 1, "colors": ["red"], "apple": 2})
    assert (err.code, err.key, err.field) == ("unknown_field", "zebra", None)
    assert err.placeholders == {"field": "zebra"}


def test_non_string_top_level_key_is_unknown() -> None:
    err = fail({"colors": ["red"], 7: 1})
    assert (err.code, err.key) == ("unknown_field", "7")


def test_version_is_checked_before_unknown_fields() -> None:
    err = fail({"sparkle": 1, "notation_version": "2.0", "colors": ["red"]})
    assert err.code == "unsupported_notation_version"
    assert err.placeholders == {"declared": "2.0", "supported": "1.0"}


def test_unknown_field_is_checked_before_the_form_count() -> None:
    assert fail({"sparkle": 1}).code == "unknown_field"


@pytest.mark.parametrize(
    "version", ["1", "1.", ".0", "1.0.0", " 1.0", "1.0\n", "١.٠", "v1.0", 1.0, None]
)
def test_invalid_notation_version(version: object) -> None:
    err = fail({"colors": ["red"], "notation_version": version})
    assert (err.code, err.field) == ("invalid_notation_version", None)
    assert err.placeholders == {"declared": str(version)}


@pytest.mark.parametrize("version", ["1." + "9" * 5000, "1.0000000000", "1234567890.0"])
def test_overlong_notation_version_is_invalid(version: str) -> None:
    err = fail({"colors": ["red"], "notation_version": version})
    assert err.code == "invalid_notation_version"
    assert "'<major>.<minor>'" in str(err)
    assert len(str(err)) < 150
    assert len(err.placeholders["declared"]) <= 60


def test_nine_digit_notation_version_parts_are_read() -> None:
    newer = zn.parse({"colors": ["red"], "notation_version": "1.999999999"})
    assert newer.notation_version == "1.999999999"
    with pytest.raises(NotationError) as info:
        zn.parse({"colors": ["red"], "notation_version": "999999999.0"})
    assert info.value.code == "unsupported_notation_version"


def test_huge_keys_give_short_errors() -> None:
    for data in (
        {"pixels": ["A"], "palette": {10**5000: "red"}},
        {"pixels": ["A"], "palette": {"x" * 5000: "red"}},
        {"x" * 5000: 1},
    ):
        err = fail(data)
        assert len(str(err)) < 150
        assert err.key is not None and len(err.key) <= 60


@pytest.mark.parametrize("version", ["1.0", "1.00", "01.0", "1.12"])
def test_supported_versions(version: str) -> None:
    pattern = zn.parse({"colors": ["red"], "notation_version": version})
    assert pattern.notation_version == version


def test_majors_compare_as_integers() -> None:
    assert fail({"colors": ["red"], "notation_version": "0.9"}).code == (
        "unsupported_notation_version"
    )
    assert fail({"colors": ["red"], "notation_version": "10.0"}).code == (
        "unsupported_notation_version"
    )


def test_no_note_without_a_newer_minor() -> None:
    err = fail({"colors": [], "notation_version": "1.0", "sparkle": 1})
    assert "declares notation" not in str(err)
    err = fail({"colors": ["red"], "notation_version": "2.3"})
    assert "declares notation" not in str(err)


def test_note_keeps_the_error_details() -> None:
    err = fail({"pixels": ["AX"], "palette": PAL, "notation_version": "1.1"})
    assert isinstance(err, NotationError)
    assert (err.code, err.field, err.row, err.column, err.key) == (
        "unknown_palette_key",
        "pixels",
        0,
        1,
        "X",
    )
    assert str(err).endswith(
        "This pattern declares notation 1.1; this reader supports 1.0."
    )


def test_note_on_a_color_error() -> None:
    with pytest.raises(ColorError, match="declares notation 1.2"):
        zn.parse({"colors": ["blurple"], "notation_version": "1.2"})


@pytest.mark.parametrize(
    ("data", "forms"),
    [
        ({"colors": [], "gradient": []}, "colors, gradient"),
        ({"palette": PAL, "colors": []}, "pixels, colors"),
        ({"segments": [], "pixels": ["A"], "palette": PAL}, "pixels, segments"),
        (
            {"colors": [], "gradient": [], "segments": [], "pixels": []},
            "pixels, colors, gradient, segments",
        ),
    ],
)
def test_multiple_forms(data: Any, forms: str) -> None:
    err = fail(data)
    assert (err.code, err.field) == ("multiple_forms", None)
    assert err.placeholders == {"forms": forms}


def test_form_count_with_only_a_version() -> None:
    assert fail({"notation_version": "1.0"}).code == "no_form"


def test_palette_without_pixels() -> None:
    err = fail({"palette": PAL})
    assert (err.code, err.field) == ("palette_without_pixels", "palette")


def test_pixels_without_palette_field() -> None:
    assert fail({"pixels": ["A"]}).field == "pixels"


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ({"pixels": "A", "palette": PAL}, "pixels"),
        ({"pixels": ["A", 1], "palette": PAL}, "pixels"),
        ({"pixels": {"A": 1}, "palette": PAL}, "pixels"),
        ({"pixels": ["A"], "palette": ["A"]}, "palette"),
        ({"colors": "red"}, "colors"),
        ({"gradient": {"red": 1}}, "gradient"),
        ({"segments": None}, "segments"),
    ],
)
def test_wrong_form_field_type(data: Any, field: str) -> None:
    err = fail(data)
    assert (err.code, err.field) == ("invalid_request", field)
    assert "expected" in err.placeholders


def test_form_count_comes_before_field_types() -> None:
    assert fail({"colors": "red", "gradient": "blue"}).code == "multiple_forms"
    assert fail({"pixels": "A"}).code == "pixels_without_palette"


def test_pixels_type_is_checked_before_palette_type() -> None:
    assert fail({"pixels": "A", "palette": []}).field == "pixels"


def test_tuples_are_arrays() -> None:
    pattern = zn.parse({"pixels": ("A", "B"), "palette": PAL})
    assert isinstance(pattern._form, PixelsForm)
    assert len(pattern._form.rows) == 2
    assert zn.parse({"colors": ("red",)})._form == ColorsForm((RED,))


# --- the palette ---------------------------------------------------------------


@pytest.mark.parametrize("key", ["-", "~", "/", "*", "?", " ", "", "AB", "🎃️"])
def test_invalid_palette_keys(key: str) -> None:
    err = fail({"pixels": ["A"], "palette": {"A": "red", key: "blue"}})
    assert (err.code, err.field, err.key) == ("invalid_palette_key", "palette", key)
    assert err.placeholders == {"key": key}


def test_non_string_palette_key() -> None:
    err = fail({"pixels": ["A"], "palette": {1: "red"}})
    assert (err.code, err.key) == ("invalid_palette_key", "1")


def test_palette_is_checked_in_key_order() -> None:
    err = fail({"pixels": ["A"], "palette": {"A": "blurple", "-": "red"}})
    assert (err.code, err.field, err.key) == ("unknown_color", "palette", "A")
    err = fail({"pixels": ["A"], "palette": {"-": "blurple", "A": "red"}})
    assert err.code == "invalid_palette_key"


def test_palette_comes_before_rows() -> None:
    err = fail({"pixels": ["X"], "palette": {"A": "blurple"}})
    assert err.code == "unknown_color"


def test_rows_are_checked_top_to_bottom() -> None:
    err = fail({"pixels": ["A", "AB*?", "X"], "palette": PAL})
    assert (err.code, err.row, err.column) == ("star_not_last", 1, 2)


def test_single_code_point_keys() -> None:
    pattern = zn.parse({"pixels": ["🎃é"], "palette": {"🎃": "orange", "é": "red"}})
    assert isinstance(pattern._form, PixelsForm)
    assert [t.column for t in pattern._form.rows[0]] == [0, 1]


def test_special_palette_values() -> None:
    pattern = zn.parse(
        {
            "pixels": ["AK-O~A"],
            "palette": {"A": "red", "K": "use_current", "O": "turn_off"},
        }
    )
    assert isinstance(pattern._form, PixelsForm)
    assert pattern._form.rows[0] == (
        Letter(RED, None, 0),
        Keep(1),
        Gap("-", 1, 2),
        Letter(Special.TURN_OFF, None, 3),
        Gap("~", 1, 4),
        Letter(RED, None, 5),
    )


# --- tokenize_row ---------------------------------------------------------------

TPAL: dict[str, RGBf | Special] = {
    "A": RED,
    "B": BLUE,
    "K": Special.USE_CURRENT,
    "O": Special.TURN_OFF,
}


def tokens(row: str) -> tuple[object, ...]:
    return tokenize_row(row, TPAL, row_index=0)


def row_error(row: str, row_index: int = 0) -> NotationError:
    with pytest.raises(NotationError) as info:
        tokenize_row(row, TPAL, row_index=row_index)
    return info.value


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        ("A", (Letter(RED, None, 0),)),
        ("A/", (Letter(RED, 1, 0),)),
        ("AB", (Letter(RED, None, 0), Letter(BLUE, None, 1))),
        ("?", (Keep(0),)),
        ("K", (Keep(0),)),
        ("?-", (Keep(0), Gap("-", 1, 1))),
        ("K--A", (Keep(0), Gap("-", 2, 1), Letter(RED, None, 3))),
        ("A/-", (Letter(RED, 1, 0), Gap("-", 1, 2))),
        ("A--", (Letter(RED, None, 0), Gap("-", 2, 1))),
        ("A/~B", (Letter(RED, 1, 0), Gap("~", 1, 2), Letter(BLUE, None, 3))),
        ("A~", (Letter(RED, None, 0), Gap("~", 1, 1))),
        ("A~~", (Letter(RED, None, 0), Gap("~", 2, 1))),
        ("-A", (Gap("-", 1, 0), Letter(RED, None, 1))),
        ("--?", (Gap("-", 2, 0), Keep(2))),
        ("~~A~", (Gap("~", 2, 0), Letter(RED, None, 2), Gap("~", 1, 3))),
        ("~", (Gap("~", 1, 0),)),
        ("~~", (Gap("~", 2, 0),)),
        (
            "O~O",
            (
                Letter(Special.TURN_OFF, None, 0),
                Gap("~", 1, 1),
                Letter(Special.TURN_OFF, None, 2),
            ),
        ),
        ("A*", (Letter(RED, None, 0), Star(1))),
        ("?*", (Keep(0), Star(1))),
        ("A//B/*", (Letter(RED, 2, 0), Letter(BLUE, 1, 3), Star(5))),
    ],
)
def test_tokenize_row(row: str, expected: tuple[object, ...]) -> None:
    assert tokens(row) == expected


@pytest.mark.parametrize(
    ("row", "code", "column", "key"),
    [
        ("", "empty_row", None, None),
        ("A B", "unknown_palette_key", 1, " "),
        ("a", "unknown_palette_key", 0, "a"),
        ("AX?/", "unknown_palette_key", 1, "X"),
        ("/", "slash_needs_letter", 0, None),
        ("?/", "slash_needs_letter", 1, None),
        ("K/", "slash_needs_letter", 1, None),
        ("A-/", "slash_needs_letter", 2, None),
        ("A~/", "slash_needs_letter", 2, None),
        ("-/", "slash_needs_letter", 1, None),
        ("A~-B", "dash_needs_zone", 2, None),
        ("A~?", "blend_beside_keep", 1, None),
        ("A~~K", "blend_beside_keep", 2, None),
        ("?~A", "blend_beside_keep", 1, None),
        ("K~~A", "blend_beside_keep", 1, None),
        ("~?", "blend_beside_keep", 0, None),
        ("A-~B", "blend_needs_letters", 2, None),
        ("-~A", "blend_needs_letters", 1, None),
        ("A*B", "star_not_last", 1, None),
        ("A**", "star_not_last", 1, None),
        ("*A", "star_not_last", 0, None),
        ("A-B*", "stretch_before_star", 3, None),
        ("A~*", "stretch_before_star", 2, None),
        ("~A*", "stretch_before_star", 2, None),
        ("-*", "stretch_before_star", 1, None),
        ("*", "nothing_to_repeat", 0, None),
    ],
)
def test_tokenize_row_errors(
    row: str, code: str, column: int | None, key: str | None
) -> None:
    err = row_error(row, row_index=3)
    assert (err.code, err.field, err.row, err.column, err.key) == (
        code,
        "pixels",
        3,
        column,
        key,
    )
    expected = {"row": "3"}
    if column is not None:
        expected["column"] = str(column)
    if key is not None:
        expected["key"] = key
    assert err.placeholders == expected


# --- colors ---------------------------------------------------------------------


def test_colors_entries() -> None:
    pattern = zn.parse({"colors": ["red", "use_current", "turn_off", [0, 0, 255]]})
    assert pattern._form == ColorsForm(
        (RED, Special.USE_CURRENT, Special.TURN_OFF, BLUE)
    )


def test_empty_colors_is_accepted_at_parse() -> None:
    assert zn.parse({"colors": []})._form == ColorsForm(())


def test_colors_error_location() -> None:
    err = fail({"colors": ["red", "red", "blurple"]})
    assert (err.code, err.field, err.column) == ("unknown_color", "colors", 2)


# --- gradient -------------------------------------------------------------------


def test_gradient_stops() -> None:
    pattern = zn.parse({"gradient": ["red", "turn_off"]})
    assert pattern._form == GradientForm((RED, Special.TURN_OFF))


def test_gradient_errors() -> None:
    err = fail({"gradient": []})
    assert (err.code, err.field) == ("empty_gradient", "gradient")
    err = fail({"gradient": ["red", "use_current", "blurple"]})
    assert (err.code, err.field, err.column) == ("keep_in_gradient", "gradient", 1)
    assert err.placeholders == {"index": "1"}
    err = fail({"gradient": ["blurple", "use_current"]})
    assert (err.code, err.field, err.column) == ("unknown_color", "gradient", 0)


# --- segments -------------------------------------------------------------------


def test_segments() -> None:
    pattern = zn.parse(
        {
            "segments": [
                {"start": 90, "end": 10.5, "color": "use_current"},
                {"start": 0.1, "end": 100, "red": 255, "green": 0, "blue": 0},
            ]
        }
    )
    assert pattern._form == SegmentsForm(
        (
            Segment(Fraction(90), Fraction(10.5), Special.USE_CURRENT, 0),
            Segment(Fraction(0.1), Fraction(100), RED, 1),
        )
    )
    first = pattern._form.segments[1].start  # type: ignore[union-attr]
    assert first == Fraction(3602879701896397, 36028797018963968)


def test_empty_segments_is_accepted() -> None:
    assert zn.parse({"segments": []})._form == SegmentsForm(())


@pytest.mark.parametrize(
    "segment",
    [
        "red",
        ["start", 0],
        {"start": 0, "end": 10, "color": "red", "hue": 30},
        {"start": 0, "end": 10},
        {"end": 10, "color": "red"},
        {"start": 0, "color": "red"},
        {"start": "0", "end": 10, "color": "red"},
        {"start": 0, "end": None, "color": "red"},
        {"start": True, "end": 10, "color": "red"},
        {"start": 0, "end": float("inf"), "color": "red"},
        {"start": float("-inf"), "end": 10, "color": "red"},
        {"start": 0, "end": float("nan"), "color": "red"},
        {"start": 0, "end": 100.5, "color": "red"},
        {"start": -0.1, "end": 10, "color": "red"},
        {"start": 50.0, "end": 50, "color": "red"},
    ],
)
def test_invalid_segments(segment: object) -> None:
    err = fail({"segments": [{"start": 0, "end": 1, "color": "red"}, segment]})
    assert isinstance(err, NotationError)
    assert (err.code, err.field, err.column) == ("invalid_segment", "segments", 1)
    assert err.placeholders == {"index": "1"}


@pytest.mark.parametrize(
    ("segment", "message"),
    [
        ({"start": 0, "end": float("inf"), "color": "red"}, "has an end that"),
        ({"start": float("nan"), "end": 1, "color": "red"}, "has a start that"),
        ({"start": 0, "end": 101, "color": "red"}, "has an end outside"),
        ({"start": -1, "end": 1, "color": "red"}, "has a start outside"),
    ],
)
def test_segment_bound_messages(segment: object, message: str) -> None:
    assert message in str(fail({"segments": [segment]}))


def test_segment_bounds_at_the_limits() -> None:
    pattern = zn.parse({"segments": [{"start": 100, "end": 0.0, "color": "red"}]})
    assert pattern._form == SegmentsForm((Segment(Fraction(100), Fraction(0), RED, 0),))


def test_segment_color_errors() -> None:
    err = fail({"segments": [{"start": 0, "end": 10, "color": "blurple"}]})
    assert (err.code, err.field, err.column) == ("unknown_color", "segments", 0)
    err = fail({"segments": [{"start": 0, "end": 10, "hue": 400}]})
    assert (err.code, err.field, err.column) == ("out_of_range", "segments", 0)


def test_segment_shape_is_checked_before_its_color() -> None:
    err = fail({"segments": [{"start": 0, "end": 0, "color": "blurple"}]})
    assert err.code == "invalid_segment"
