"""Tokenize `pixels` rows (SPEC.md section 3).

A row is read one code point at a time, from left to right. Every check that
doesn't depend on the dimensions or the layout is made here, when its
character is read. Seam gaps (a row that starts with `-` or `~`, or ends with
`~`) are accepted, and are checked when the row is fitted. So is a `-` right
after a leading `~` run, which touches the seam gap.
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Literal

from led_zone_notation.colors.types import Special, WorkingColor
from led_zone_notation.errors import NotationError


@dataclass(frozen=True, slots=True)
class Letter:
    """A palette key that paints zones with its color.

    Attributes:
        color: The key's color in the working model, or `Special.TURN_OFF`.
        width: The number of `/` after the letter, or None for a plain letter
            (one zone, plus any share of a following gap).
        column: The letter's column in the row.
    """

    color: WorkingColor | Special
    width: int | None
    column: int


@dataclass(frozen=True, slots=True)
class Keep:
    """One zone left as is: `?` or a palette key whose value is `use_current`."""

    column: int


@dataclass(frozen=True, slots=True)
class Gap:
    """A run of `-` (repeat) or `~` (blend) that stretches at fitting.

    Attributes:
        kind: `-` or `~`.
        count: The number of characters in the run, which is its weight.
        column: The column of the run's first character.
    """

    kind: Literal["-", "~"]
    count: int
    column: int


@dataclass(frozen=True, slots=True)
class Star:
    """`*` at the end of a row: repeat the row so far until it is full."""

    column: int


Token = Letter | Keep | Gap | Star

_Kind = Literal["letter", "keep", "/", "-", "~", "*"]


def _error(
    code: str,
    message: str,
    row: int,
    column: int | None = None,
    key: str | None = None,
) -> NotationError:
    placeholders: dict[str, object] = {"row": row}
    if column is not None:
        placeholders["column"] = column
    if key is not None:
        placeholders["key"] = key
    return NotationError(
        code,
        message,
        field="pixels",
        row=row,
        column=column,
        key=key,
        placeholders=placeholders,
    )


def _kind(
    char: str, palette: Mapping[str, WorkingColor | Special], row: int, column: int
) -> _Kind:
    if char in palette:
        return "keep" if palette[char] is Special.USE_CURRENT else "letter"
    if char == "?":
        return "keep"
    if char == "/":
        return "/"
    if char == "-":
        return "-"
    if char == "~":
        return "~"
    if char == "*":
        return "*"
    raise _error(
        "unknown_palette_key",
        f"Row {row}, column {column}: {char!r} is not a palette key or an operator.",
        row,
        column,
        char,
    )


def tokenize_row(
    row: str, palette: Mapping[str, WorkingColor | Special], *, row_index: int
) -> tuple[Token, ...]:
    """Split one `pixels` row into tokens, checking it from left to right.

    Args:
        row: The row as written.
        palette: The palette, with every value already in the working model.
        row_index: The row's index, for errors.

    Returns:
        The row's letters, keeps, gaps and star, in row order.

    Raises:
        NotationError: The row breaks a rule of SPEC.md section 3.3.
    """
    if not row:
        raise _error("empty_row", f"Row {row_index} is empty.", row_index)
    tokens: list[Token] = []
    prev: _Kind | None = None
    has_zone = False
    has_gap = False
    last = len(row) - 1
    for column, char in enumerate(row):
        kind = _kind(char, palette, row_index, column)
        where = f"Row {row_index}, column {column}"
        if prev == "~" and kind == "keep":
            raise _error(
                "blend_beside_keep",
                f"Row {row_index}, column {column - 1}: "
                "~ can't blend into a zone left as is.",
                row_index,
                column - 1,
            )
        if kind == "/":
            if prev not in ("letter", "/"):
                raise _error(
                    "slash_needs_letter",
                    f"{where}: / must follow a letter.",
                    row_index,
                    column,
                )
            letter = tokens[-1]
            assert isinstance(letter, Letter)
            tokens[-1] = replace(letter, width=(letter.width or 0) + 1)
        elif kind == "-" or kind == "~":
            # After a leading ~ run, the - is checked at output with the seam
            # rules (SPEC.md section 5.1), which need the layout.
            if kind == "-" and prev == "~" and len(tokens) > 1:
                raise _error(
                    "dash_needs_zone",
                    f"{where}: - must follow a zone, not ~.",
                    row_index,
                    column,
                )
            if kind == "~" and prev == "keep":
                raise _error(
                    "blend_beside_keep",
                    f"{where}: ~ can't blend from a zone left as is.",
                    row_index,
                    column,
                )
            if kind == "~" and prev == "-":
                raise _error(
                    "blend_needs_letters",
                    f"{where}: ~ needs a letter before it, not -.",
                    row_index,
                    column,
                )
            if prev == kind:
                gap = tokens[-1]
                assert isinstance(gap, Gap)
                tokens[-1] = replace(gap, count=gap.count + 1)
            else:
                tokens.append(Gap(kind, 1, column))
            has_gap = True
        elif kind == "*":
            if column != last:
                raise _error(
                    "star_not_last",
                    f"{where}: * must be the last character of the row.",
                    row_index,
                    column,
                )
            if has_gap:
                raise _error(
                    "stretch_before_star",
                    f"{where}: * can't repeat a row that has - or ~ in it.",
                    row_index,
                    column,
                )
            if not has_zone:
                raise _error(
                    "nothing_to_repeat",
                    f"{where}: * has nothing before it to repeat.",
                    row_index,
                    column,
                )
            tokens.append(Star(column))
        elif kind == "keep":
            tokens.append(Keep(column))
            has_zone = True
        else:
            tokens.append(Letter(palette[char], None, column))
            has_zone = True
        prev = kind
    return tuple(tokens)
