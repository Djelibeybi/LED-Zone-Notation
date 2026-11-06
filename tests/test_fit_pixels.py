"""Tests for dimensions and for fitting `pixels` rows on a linear layout."""

from fractions import Fraction
from typing import Any

import pytest

from led_zone_notation import FitError, NotationError, ZoneNotation, ZoneNotationError
from led_zone_notation.colors.types import RGBf, Special
from led_zone_notation.dimensions import parse_dimensions
from led_zone_notation.errors import shown_text
from led_zone_notation.fit import Blend, fit, largest_remainder

A, B, C = RGBf(255, 0, 0), RGBf(0, 255, 0), RGBf(0, 0, 255)
PAL = {"A": "#ff0000", "B": "#00ff00", "C": "#0000ff"}


def row(s: str, w: int, palette: dict[str, Any] | None = None) -> Any:
    pattern = ZoneNotation("rgb").parse({"pixels": [s], "palette": palette or PAL})
    return fit(pattern, w, 1, "linear")[0]


def test_largest_remainder() -> None:
    assert largest_remainder(13, [2, 4]) == [4, 9]
    assert largest_remainder(1, [1, 1]) == [1, 0]
    assert largest_remainder(0, [3, 1]) == [0, 0]
    assert largest_remainder(7, [1, 1, 1]) == [3, 2, 2]
    assert largest_remainder(3, [0, 1]) == [0, 3]


def test_examples_from_the_spec() -> None:
    assert row("A--B----C", 16) == (A,) * 5 + (B,) * 10 + (C,)
    assert row("A-B-C", 4) == (A, A, B, C)
    assert row("A//B//", 4) == (A, A, B, B)
    assert row("A/B", 2) == (A, B)
    assert row("A//B//*", 7) == (A, A, B, B, A, A, B)
    assert row("A--B", 2) == (A, B)
    assert row("?--A", 4) == (None, None, None, A)


def test_keeps_and_turn_off() -> None:
    palette = {**PAL, "K": "use_current", "O": "turn_off"}
    assert row("AKB", 3, palette) == (A, None, B)
    assert row("OK-A", 4, palette) == (Special.TURN_OFF, None, None, A)
    assert row("A?*", 5) == (A, None, A, None, A)
    assert row("A--O", 4, palette) == (A, A, A, Special.TURN_OFF)


def test_blend_positions() -> None:
    assert row("A~~~C", 5, {"A": "#ff0000", "C": "#0000ff"}) == (
        A,
        Blend(A, C, Fraction(1, 4)),
        Blend(A, C, Fraction(2, 4)),
        Blend(A, C, Fraction(3, 4)),
        C,
    )


def test_blend_next_to_turn_off_and_zero_zones() -> None:
    palette = {**PAL, "O": "turn_off"}
    assert row("A~O", 3, palette) == (
        A,
        Blend(A, Special.TURN_OFF, Fraction(1, 2)),
        Special.TURN_OFF,
    )
    assert row("A~B", 2) == (A, B)


def test_multiple_gaps_share_the_leftover() -> None:
    assert row("A-B~C", 7) == (
        A,
        A,
        A,
        B,
        Blend(B, C, Fraction(1, 3)),
        Blend(B, C, Fraction(2, 3)),
        C,
    )


@pytest.mark.parametrize(
    ("s", "w", "code", "column"),
    [
        ("A//B//", 5, "row_too_short", None),
        ("ABC", 2, "row_too_long", None),
        ("A//B//", 3, "row_too_long", None),
        ("ABC*", 2, "row_too_long", None),
        ("~A", 3, "seam_gap_on_linear", 0),
        ("A~", 3, "seam_gap_on_linear", 1),
        ("-A", 3, "seam_gap_on_linear", 0),
        ("~A~", 3, "seam_gap_on_linear", 0),
        ("A--B~~", 6, "seam_gap_on_linear", 4),
    ],
)
def test_fit_errors(s: str, w: int, code: str, column: int | None) -> None:
    with pytest.raises(ZoneNotationError) as info:
        row(s, w)
    assert info.value.code == code
    assert info.value.row == 0
    assert info.value.column == column
    assert info.value.field == "pixels"


def test_length_error_placeholders() -> None:
    with pytest.raises(FitError) as info:
        row("A//B//", 3)
    assert info.value.placeholders == {"row": "0", "needed": "4", "width": "3"}
    with pytest.raises(FitError) as info:
        row("A//B//", 5)
    assert info.value.placeholders == {"row": "0", "needed": "4", "width": "5"}


def test_seam_error_placeholders_and_row_index() -> None:
    pattern = ZoneNotation("rgb").parse({"pixels": ["AB", "A~"], "palette": PAL})
    with pytest.raises(NotationError) as info:
        fit(pattern, 2, 2, "linear")
    assert info.value.row == 1
    assert info.value.placeholders == {"row": "1", "column": "1"}


@pytest.mark.parametrize(
    ("value", "expected"),
    [("8X8", (8, 8)), ("8×8", (8, 8)), ("8x8", (8, 8)), ("82x1", (82, 1))],
)
def test_dimension_separators(value: str, expected: tuple[int, int]) -> None:
    assert parse_dimensions(value) == expected


def test_dimension_pair() -> None:
    assert parse_dimensions((25, 2)) == (25, 2)


@pytest.mark.parametrize(
    "value",
    [
        " 8x8",
        "8x8 ",
        "0x5",
        "8x",
        "x8",
        "-1x2",
        "8x8x8",
        "8.5x1",
        "٣x٣",
        "1" * 5000 + "x1",
        (8, 0),
        (True, 2),
        (8, False),
        (8.0, 2),
        (8, 2, 1),
        (8,),
        [8, 8],
        8,
        None,
    ],
)
def test_bad_dimensions(value: Any) -> None:
    with pytest.raises(NotationError) as info:
        parse_dimensions(value)
    assert info.value.code == "invalid_dimensions"
    assert info.value.field == "dimensions"
    assert info.value.row is None
    assert info.value.placeholders == {"dimensions": shown_text(value)}
    assert len(str(info.value)) < 150


def test_row_count() -> None:
    pattern = ZoneNotation("rgb").parse({"pixels": ["A", "A"], "palette": PAL})
    with pytest.raises(FitError) as info:
        fit(pattern, 1, 3, "linear")
    assert info.value.code == "row_count_mismatch"
    assert info.value.field == "pixels"
    assert info.value.row is None
    assert info.value.placeholders == {"expected": "3", "actual": "2"}


def test_matrix_rows_fit_in_order() -> None:
    pattern = ZoneNotation("rgb").parse({"pixels": ["A-B", "B-A"], "palette": PAL})
    assert fit(pattern, 3, 2, "linear") == ((A, A, B), (B, B, A))
