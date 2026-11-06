"""Fit a pattern to dimensions (SPEC.md section 4).

Fitting uses integer arithmetic only, so every reader lays a row out the same
way. A fitted row is a tuple of cells, which output then converts to colors.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction

from led_zone_notation.colors.types import Special, WorkingColor
from led_zone_notation.dimensions import Layout
from led_zone_notation.errors import FitError, NotationError
from led_zone_notation.forms import PixelsForm
from led_zone_notation.pattern import Pattern
from led_zone_notation.pixels import Gap, Keep, Letter, Star, Token


@dataclass(frozen=True, slots=True)
class Blend:
    """A zone blended between two colors.

    Attributes:
        start: The color at t = 0. May be `Special.TURN_OFF`.
        end: The color at t = 1. May be `Special.TURN_OFF`.
        t: Where the zone sits between them, as an exact fraction.
    """

    start: WorkingColor | Special
    end: WorkingColor | Special
    t: Fraction


# None is leave as is. A Special here is only `Special.TURN_OFF`.
Cell = WorkingColor | Special | Blend | None


def largest_remainder(total: int, weights: Sequence[int]) -> list[int]:
    """Share `total` between gaps by weight, with whole numbers (SPEC.md 4.1).

    Args:
        total: The whole number to share, at least 0.
        weights: One integer weight per gap, in row order. Each is at least 0
            and their sum is at least 1.

    Returns:
        One size per weight. The sizes add up to `total`, and a tie for the
        last extra zone goes to the leftmost gap.
    """
    weight_sum = sum(weights)
    shares = [total * w for w in weights]
    sizes = [share // weight_sum for share in shares]
    remainders = [share % weight_sum for share in shares]
    extra = total - sum(sizes)
    order = sorted(range(len(weights)), key=lambda i: (-remainders[i], i))
    for i in order[:extra]:
        sizes[i] += 1
    return sizes


def _zones(token: Token) -> int:
    if isinstance(token, Letter):
        return 1 if token.width is None else token.width
    if isinstance(token, Keep):
        return 1
    return 0


def _seam_gap(column: int, row_index: int) -> NotationError:
    return NotationError(
        "seam_gap_on_linear",
        f"Row {row_index}, column {column}: a row can only start with - or ~, "
        "or end with ~, on a loop.",
        field="pixels",
        row=row_index,
        column=column,
        placeholders={"row": row_index, "column": column},
    )


def _check_seams(tokens: tuple[Token, ...], row_index: int) -> None:
    first, last = tokens[0], tokens[-1]
    if isinstance(first, Gap):
        raise _seam_gap(first.column, row_index)
    if isinstance(last, Gap) and last.kind == "~":
        raise _seam_gap(last.column, row_index)


def _length_error(
    code: str, needed: int, width: int, row_index: int, reason: str
) -> FitError:
    return FitError(
        code,
        f"Row {row_index} {reason}: it needs {needed} zones and the width is {width}.",
        field="pixels",
        row=row_index,
        placeholders={"row": row_index, "needed": needed, "width": width},
    )


def _cell(token: Token) -> Cell:
    assert isinstance(token, Letter | Keep)
    return token.color if isinstance(token, Letter) else None


def _repeat(tokens: tuple[Token, ...], width: int) -> tuple[Cell, ...]:
    sequence = [cell for token in tokens for cell in (_cell(token),) * _zones(token)]
    return tuple(sequence[i % len(sequence)] for i in range(width))


def fit_pixels_row(
    tokens: tuple[Token, ...], width: int, layout: Layout, *, row_index: int
) -> tuple[Cell, ...]:
    """Fit one tokenized `pixels` row to `width` zones.

    Args:
        tokens: The row's tokens, from `tokenize_row`.
        width: The number of zones in the row, at least 1.
        layout: `linear` or `loop`. Only `linear` is fitted so far.
        row_index: The row's index, for errors.

    Returns:
        Exactly `width` cells.

    Raises:
        NotationError: `seam_gap_on_linear`.
        FitError: `row_too_long` or `row_too_short`.
    """
    if layout == "loop":  # pragma: no cover - Task 9 fits loops.
        msg = "Loop layouts are fitted by Task 9."
        raise NotImplementedError(msg)
    _check_seams(tokens, row_index)
    star = isinstance(tokens[-1], Star)
    body = tokens[:-1] if star else tokens
    fixed = sum(_zones(token) for token in body)
    leftover = width - fixed
    if leftover < 0:
        raise _length_error("row_too_long", fixed, width, row_index, "is too long")
    if star:
        return _repeat(body, width)
    gaps = [token for token in body if isinstance(token, Gap)]
    if not gaps and leftover > 0:
        raise _length_error("row_too_short", fixed, width, row_index, "is too short")
    sizes = iter(largest_remainder(leftover, [gap.count for gap in gaps]))
    cells: list[Cell] = []
    for i, token in enumerate(body):
        if isinstance(token, Gap):
            n = next(sizes)
            if token.kind == "-":
                cells.extend([cells[-1]] * n)
            else:
                before, after = body[i - 1], body[i + 1]
                assert isinstance(before, Letter)
                assert isinstance(after, Letter)
                cells.extend(
                    Blend(before.color, after.color, Fraction(j, n + 1))
                    for j in range(1, n + 1)
                )
        else:
            cells.extend([_cell(token)] * _zones(token))
    return tuple(cells)


def fit(
    pattern: Pattern, width: int, height: int, layout: Layout
) -> tuple[tuple[Cell, ...], ...]:
    """Fit a pattern to `width` x `height` zones, one tuple of cells per row.

    Args:
        pattern: A parsed pattern.
        width: The number of zones in each row, at least 1.
        height: The number of rows, at least 1.
        layout: `linear` or `loop`.

    Returns:
        `height` rows of `width` cells each.

    Raises:
        NotationError: A seam gap on a linear layout.
        FitError: A row count, or a row, that doesn't fit.
    """
    form = pattern.form
    if not isinstance(form, PixelsForm) or layout == "loop":  # pragma: no cover
        msg = "Only pixels on a linear layout is fitted so far; Task 9 adds the rest."
        raise NotImplementedError(msg)
    if len(form.rows) != height:
        raise FitError(
            "row_count_mismatch",
            f"The pattern has {len(form.rows)} rows and the height is {height}.",
            field="pixels",
            placeholders={"expected": height, "actual": len(form.rows)},
        )
    return tuple(
        fit_pixels_row(tokens, width, layout, row_index=i)
        for i, tokens in enumerate(form.rows)
    )
