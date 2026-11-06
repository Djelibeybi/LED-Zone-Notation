"""Tests for fitting loops, `gradient`, `segments` and `colors`."""

from fractions import Fraction
from typing import Any

import pytest

from led_zone_notation import (
    HSBK,
    FitError,
    NotationError,
    ZoneNotation,
    ZoneNotationError,
)
from led_zone_notation.colors.blend import blend
from led_zone_notation.colors.types import Special
from led_zone_notation.fit import Blend, Cell, fit

R, G, B = HSBK(0, 100, 100, 3500), HSBK(120, 100, 100, 3500), HSBK(240, 100, 100, 3500)
zn = ZoneNotation("hsbk")
PAL = {"R": R.to_dict(), "G": G.to_dict(), "B": B.to_dict()}


def resolve(cell: Cell) -> HSBK:
    color = blend(cell.start, cell.end, cell.t) if isinstance(cell, Blend) else cell
    assert isinstance(color, HSBK)
    return color


def hues(cells: tuple[Cell, ...]) -> list[float]:
    return [round(float(resolve(c).hue), 6) for c in cells]


def loop_row(s: str, w: int, palette: dict[str, Any] | None = None) -> Any:
    pattern = zn.parse({"pixels": [s], "palette": palette or PAL})
    return fit(pattern, w, 1, "loop")[0]


def test_loop_seam_blend() -> None:
    cells = fit(zn.parse({"pixels": ["~R~~G~~B~"], "palette": PAL}), 9, 1, "loop")[0]
    assert hues(cells) == [320, 0, 40, 80, 120, 160, 200, 240, 280]


def test_loop_leading_dash_repeats_last_letter() -> None:
    cells = fit(zn.parse({"pixels": ["-R--B"], "palette": PAL}), 5, 1, "loop")[0]
    assert cells == (B, R, R, R, B)  # leading gap weight 1, R-gap weight 2: L=3 -> 1, 2


def test_gradient_linear_and_loop() -> None:
    pat = zn.parse({"gradient": [R.to_dict(), G.to_dict(), B.to_dict()]})
    assert hues(fit(pat, 5, 1, "linear")[0]) == [0, 60, 120, 180, 240]
    assert hues(fit(pat, 6, 1, "loop")[0]) == [0, 60, 120, 180, 240, 300]
    assert fit(pat, 3, 2, "linear")[0] == fit(pat, 3, 2, "linear")[1]  # every row
    assert hues(fit(pat, 1, 1, "linear")[0]) == [0]  # width 1 takes the first stop


def test_segments() -> None:
    pat = zn.parse(
        {
            "segments": [
                {"start": 0, "end": 30, **R.to_dict()},
                {"start": 20, "end": 50, **B.to_dict()},
            ]
        }
    )
    cells = fit(pat, 10, 1, "linear")[0]
    assert cells[:5] == (R, R, B, B, B) and cells[5:] == (Special.TURN_OFF,) * 5
    wrap = zn.parse({"segments": [{"start": 90, "end": 10, **G.to_dict()}]})
    cells = fit(wrap, 10, 1, "loop")[0]
    assert cells[0] == G and cells[9] == G and cells[1:9] == (Special.TURN_OFF,) * 8
    with pytest.raises(NotationError) as info:
        fit(wrap, 10, 1, "linear")
    assert info.value.code == "invalid_segment" and info.value.column == 0


def test_colors_count() -> None:
    pat = zn.parse({"colors": [R.to_dict(), "use_current", "turn_off", B.to_dict()]})
    assert fit(pat, 2, 2, "linear") == ((R, None), (Special.TURN_OFF, B))
    with pytest.raises(FitError) as info:
        fit(pat, 3, 1, "linear")
    assert info.value.code == "wrong_color_count"
    assert info.value.placeholders == {"expected": "3", "actual": "4"}


def test_degenerate_fits() -> None:
    assert fit(zn.parse({"pixels": ["R~"], "palette": PAL}), 1, 1, "loop")[0] == (R,)
    full = zn.parse({"segments": [{"start": 0, "end": 100, **G.to_dict()}]})
    assert fit(full, 1, 1, "linear")[0] == (G,)


# --- loops: pixels ------------------------------------------------------------


def test_seam_gap_split_and_order() -> None:
    # Trailing part only (b = 0): every seam zone sits at the end of the row.
    assert loop_row("RG~~", 5) == (
        R,
        G,
        Blend(G, R, Fraction(1, 4)),
        Blend(G, R, Fraction(2, 4)),
        Blend(G, R, Fraction(3, 4)),
    )
    # Leading part only (a = 0): every seam zone sits at the start.
    assert loop_row("~RG", 4) == (
        Blend(G, R, Fraction(1, 3)),
        Blend(G, R, Fraction(2, 3)),
        R,
        G,
    )
    # One seam zone split 1:1 goes to the trailing part, which is listed first.
    assert loop_row("~RG~", 3) == (R, G, Blend(G, R, Fraction(1, 2)))
    # The seam gap is listed first when it has a leading part, so it wins the
    # tie with R--G for the single leftover zone.
    assert loop_row("~R--G~", 3) == (R, G, Blend(G, R, Fraction(1, 2)))
    # With only a trailing part it is listed last, and R-G wins the tie.
    assert loop_row("R-G~", 3) == (R, R, G)


def test_loop_rows_without_seam_gaps_fit_as_on_linear() -> None:
    assert loop_row("R-G", 4) == (R, R, R, G)
    assert loop_row("RG*", 5) == (R, G, R, G, R)
    assert loop_row("R?-", 4) == (R, None, None, None)


def test_leading_dash_skips_a_trailing_keep() -> None:
    assert loop_row("-R?", 4) == (R, R, R, None)
    assert loop_row("-R/B?", 5) == (B, B, R, B, None)


def test_seam_blend_with_turn_off_and_fixed_width() -> None:
    palette = {**PAL, "O": "turn_off"}
    assert loop_row("~R//O", 4, palette) == (
        Blend(Special.TURN_OFF, R, Fraction(1, 2)),
        R,
        R,
        Special.TURN_OFF,
    )


@pytest.mark.parametrize(
    ("s", "code", "column"),
    [
        ("~RG?", "blend_beside_keep", 0),
        ("~RGK", "blend_beside_keep", 0),
        ("~RG-", "blend_needs_letters", 0),
        ("~~", "blend_needs_letters", 0),
        ("~-", "blend_needs_letters", 0),
        ("~-?", "blend_needs_letters", 0),
        ("~-R", "dash_needs_zone", 1),
        ("-R~", "dash_needs_zone", 0),
        ("-", "nothing_to_repeat", 0),
        ("-?", "nothing_to_repeat", 0),
        ("?R~", "blend_beside_keep", 2),
        ("KR~~", "blend_beside_keep", 3),
    ],
)
def test_loop_seam_errors(s: str, code: str, column: int) -> None:
    palette = {**PAL, "K": "use_current"}
    with pytest.raises(NotationError) as info:
        loop_row(s, 6, palette)
    err = info.value
    assert (err.code, err.field, err.row, err.column) == (code, "pixels", 0, column)
    assert err.placeholders == {"row": "0", "column": str(column)}


def test_seam_checks_wait_for_output() -> None:
    # These rows parse; their seam checks need the layout.
    for s in ("~-", "~-R", "~RG?", "~~"):
        pattern = zn.parse({"pixels": [s], "palette": PAL})
        with pytest.raises(NotationError) as info:
            fit(pattern, 4, 1, "linear")
        assert (info.value.code, info.value.column) == ("seam_gap_on_linear", 0)


def test_loop_seam_error_reports_its_row() -> None:
    pattern = zn.parse({"pixels": ["R", "~~"], "palette": PAL})
    with pytest.raises(NotationError) as info:
        fit(pattern, 1, 2, "loop")
    assert (info.value.code, info.value.row) == ("blend_needs_letters", 1)


def test_loop_length_errors() -> None:
    with pytest.raises(FitError) as info:
        loop_row("RGB~", 2)
    assert info.value.code == "row_too_long"
    with pytest.raises(FitError) as info:
        loop_row("RG", 3)
    assert info.value.code == "row_too_short"


# --- gradient -----------------------------------------------------------------


def test_gradient_positions_are_exact() -> None:
    pat = zn.parse({"gradient": [R.to_dict(), B.to_dict()]})
    assert fit(pat, 4, 1, "linear")[0] == (
        R,
        Blend(R, B, Fraction(1, 3)),
        Blend(R, B, Fraction(2, 3)),
        B,
    )
    assert fit(pat, 3, 1, "loop")[0] == (
        R,
        Blend(R, B, Fraction(2, 3)),
        Blend(B, R, Fraction(1, 3)),
    )


def test_gradient_single_stop_and_turn_off() -> None:
    one = zn.parse({"gradient": [G.to_dict()]})
    assert fit(one, 3, 2, "loop") == ((G, G, G), (G, G, G))
    off = zn.parse({"gradient": [R.to_dict(), "turn_off"]})
    assert fit(off, 3, 1, "linear")[0] == (
        R,
        Blend(R, Special.TURN_OFF, Fraction(1, 2)),
        Special.TURN_OFF,
    )
    assert resolve(fit(off, 3, 1, "linear")[0][1]) == HSBK(0, 100, 50, 3500)


# --- segments -----------------------------------------------------------------


def test_segment_bounds_are_half_open_at_midpoints() -> None:
    # Midpoints of 4 columns are 12.5, 37.5, 62.5 and 87.5.
    pat = zn.parse({"segments": [{"start": 12.5, "end": 62.5, "color": "red"}]})
    off = Special.TURN_OFF
    cells = fit(pat, 4, 1, "linear")[0]
    assert cells[0] != off and cells[1] == cells[0] and cells[2:] == (off, off)


def test_segment_use_current_and_rows() -> None:
    pat = zn.parse(
        {
            "segments": [
                {"start": 0, "end": 100, **R.to_dict()},
                {"start": 50, "end": 100, "color": "use_current"},
            ]
        }
    )
    assert fit(pat, 2, 2, "loop") == ((R, None), (R, None))


def test_first_wrapping_segment_is_reported_on_linear() -> None:
    pat = zn.parse(
        {
            "segments": [
                {"start": 0, "end": 10, **R.to_dict()},
                {"start": 80, "end": 20, **R.to_dict()},
                {"start": 90, "end": 10, **R.to_dict()},
            ]
        }
    )
    with pytest.raises(NotationError) as info:
        fit(pat, 4, 1, "linear")
    err = info.value
    assert (err.code, err.field, err.row, err.column) == (
        "invalid_segment",
        "segments",
        None,
        1,
    )
    assert err.placeholders == {"index": "1"}


# --- colors -------------------------------------------------------------------


def test_colors_error_location() -> None:
    pat = zn.parse({"colors": ["red"]})
    with pytest.raises(ZoneNotationError) as info:
        fit(pat, 2, 1, "loop")
    err = info.value
    assert (err.field, err.row, err.column) == ("colors", None, None)


@pytest.mark.parametrize(
    ("s", "code"),
    [
        ("~?", "blend_beside_keep"),
        ("~-~R", "blend_needs_letters"),
        ("~-/R", "slash_needs_letter"),
        ("~-*", "stretch_before_star"),
    ],
)
def test_parse_errors_come_before_seam_checks(s: str, code: str) -> None:
    with pytest.raises(NotationError) as info:
        zn.parse({"pixels": [s], "palette": PAL})
    assert (info.value.code, info.value.column) == (code, 0 if s == "~?" else 2)
