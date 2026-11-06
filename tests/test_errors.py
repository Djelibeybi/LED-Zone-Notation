import copy
import pickle
from collections.abc import Callable

import pytest

from led_zone_notation import ColorError, FitError, NotationError, ZoneNotationError
from led_zone_notation.errors import shown, shown_text


def test_attributes_and_placeholders_are_strings() -> None:
    err = FitError(
        "row_too_long",
        "Row 2 needs 30 zones but has 25.",
        field="pixels",
        row=2,
        placeholders={"row": 2, "needed": 30, "width": 25},
    )
    assert isinstance(err, ZoneNotationError)
    assert isinstance(err, ValueError)
    assert (err.code, err.field, err.row, err.column, err.key) == (
        "row_too_long",
        "pixels",
        2,
        None,
        None,
    )
    assert err.placeholders == {"row": "2", "needed": "30", "width": "25"}
    assert str(err) == "Row 2 needs 30 zones but has 25."


def test_defaults_are_empty() -> None:
    err = ColorError("unknown_color", "Unknown color 'x'.")
    assert (err.field, err.row, err.column, err.key) == (None, None, None, None)
    assert err.placeholders == {}


def test_with_note_keeps_everything_but_the_message() -> None:
    err = NotationError("unknown_field", "Unknown field 'sparkle'.", key="sparkle")
    noted = err.with_note(
        "This pattern declares notation 1.3; this reader supports 1.0."
    )
    assert noted is not err
    assert type(noted) is NotationError
    assert noted.code == "unknown_field"
    assert noted.key == "sparkle"
    assert str(noted) == (
        "Unknown field 'sparkle'. "
        "This pattern declares notation 1.3; this reader supports 1.0."
    )
    assert str(err) == "Unknown field 'sparkle'."


def test_with_note_copies_every_attribute() -> None:
    err = FitError(
        "row_too_short",
        "Short.",
        field="pixels",
        row=1,
        column=3,
        key="k",
        placeholders={"n": 4},
    )
    noted = err.with_note("Note.")
    assert type(noted) is FitError
    assert (noted.code, noted.field, noted.row, noted.column, noted.key) == (
        "row_too_short",
        "pixels",
        1,
        3,
        "k",
    )
    assert noted.placeholders == {"n": "4"}
    assert noted.placeholders is not err.placeholders


@pytest.mark.parametrize(
    "duplicate",
    [copy.copy, copy.deepcopy, lambda e: pickle.loads(pickle.dumps(e))],  # pyright: ignore[reportUnknownLambdaType]
    ids=["copy", "deepcopy", "pickle"],
)
def test_errors_copy_and_pickle(duplicate: Callable[[object], object]) -> None:
    err = ColorError(
        "out_of_range",
        "hue must be from 0 to 360.",
        field="palette",
        row=1,
        column=2,
        key="A",
        placeholders={"component": "hue", "value": 400},
    )
    err.add_note("a note")
    again = duplicate(err)
    assert type(again) is ColorError
    assert isinstance(again, ColorError)
    assert again is not err
    assert str(again) == str(err)
    assert again.args == err.args
    assert (
        again.code,
        again.field,
        again.row,
        again.column,
        again.key,
        again.placeholders,
    ) == ("out_of_range", "palette", 1, 2, "A", {"component": "hue", "value": "400"})
    assert again.__notes__ == ["a note"]


@pytest.mark.parametrize(
    "value",
    [
        1,
        -2.5,
        "a'b",
        "",
        None,
        True,
        [],
        [1, "x"],
        (),
        (1,),
        (1, 2),
        {},
        {"a": [1, (2,)]},
    ],
)
def test_short_values_are_shown_in_full(value: object) -> None:
    assert shown(value) == repr(value)
    assert shown_text(value) == str(value)


def _nested(depth: int) -> list[object]:
    outer: list[object] = []
    inner = outer
    for _ in range(depth):
        child: list[object] = []
        inner.append(child)
        inner = child
    return outer


class _BadRepr:
    def __repr__(self) -> str:
        raise RuntimeError


@pytest.mark.parametrize(
    "value",
    [
        "x" * 5000,
        10**5000,
        list(range(5000)),
        tuple(range(5000)),
        {i: i for i in range(5000)},
        _nested(2000),
        [_BadRepr()],
    ],
    ids=["str", "int", "list", "tuple", "dict", "nested", "bad-repr"],
)
def test_long_values_are_cut(value: object) -> None:
    assert len(shown(value)) <= 60
    assert len(shown_text(value)) <= 60


def test_placeholders_are_cut() -> None:
    err = ColorError("unknown_color", "x", placeholders={"value": "y" * 500})
    assert err.placeholders["value"] == "y" * 57 + "..."
