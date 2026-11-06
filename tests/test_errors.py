from led_zone_notation import ColorError, FitError, NotationError, ZoneNotationError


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
