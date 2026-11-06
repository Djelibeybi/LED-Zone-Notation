"""Fit a pattern to dimensions (SPEC.md sections 4 to 6).

Fitting uses exact arithmetic only (integers and fractions), so every reader
lays a row out the same way. A fitted row is a tuple of cells, which output
then converts to colors. Blends are left as `Blend` for output to compute.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import TYPE_CHECKING

from led_zone_notation.colors.types import Special, WorkingColor
from led_zone_notation.dimensions import Layout
from led_zone_notation.errors import FitError, NotationError
from led_zone_notation.forms import (
    ColorsForm,
    GradientForm,
    PixelsForm,
    Segment,
    invalid_segment,
)
from led_zone_notation.pixels import Gap, Keep, Letter, Star, Token

if TYPE_CHECKING:  # pattern.py imports output, which imports this module
    from led_zone_notation.pattern import Pattern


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


def _is_gap(token: Token, kind: str) -> bool:
    return isinstance(token, Gap) and token.kind == kind


def _row_error(code: str, message: str, row_index: int, column: int) -> NotationError:
    return NotationError(
        code,
        f"Row {row_index}, column {column}: {message}",
        field="pixels",
        row=row_index,
        column=column,
        placeholders={"row": row_index, "column": column},
    )


def _check_linear_seams(tokens: tuple[Token, ...], row_index: int) -> None:
    first, last = tokens[0], tokens[-1]
    message = "a row can only start with - or ~, or end with ~, on a loop."
    if isinstance(first, Gap):
        raise _row_error("seam_gap_on_linear", message, row_index, first.column)
    if _is_gap(last, "~"):
        assert isinstance(last, Gap)
        raise _row_error("seam_gap_on_linear", message, row_index, last.column)


def _check_loop_seams(tokens: tuple[Token, ...], row_index: int) -> None:
    """Check the rules that read across the seam (SPEC.md section 5.1)."""
    first, last = tokens[0], tokens[-1]
    has_letter = any(isinstance(token, Letter) for token in tokens)
    if not has_letter and any(_is_gap(token, "~") for token in tokens):
        raise _row_error(
            "blend_needs_letters", "~ needs a letter to blend.", row_index, 0
        )
    if _is_gap(first, "~"):
        if isinstance(last, Keep):
            raise _row_error(
                "blend_beside_keep",
                "~ can't blend from a zone left as is across the seam.",
                row_index,
                0,
            )
        if _is_gap(last, "-"):
            raise _row_error(
                "blend_needs_letters",
                "~ needs a letter before it across the seam, not -.",
                row_index,
                0,
            )
        second = tokens[1]
        if _is_gap(second, "-"):
            assert isinstance(second, Gap)
            raise _row_error(
                "dash_needs_zone",
                "- must follow a zone, not ~.",
                row_index,
                second.column,
            )
    elif _is_gap(first, "-"):
        if _is_gap(last, "~"):
            raise _row_error(
                "dash_needs_zone",
                "- must follow a zone, not ~ across the seam.",
                row_index,
                0,
            )
        if not has_letter:
            raise _row_error(
                "nothing_to_repeat", "- has no letter to repeat.", row_index, 0
            )
    elif _is_gap(last, "~") and isinstance(first, Keep):
        assert isinstance(last, Gap)
        raise _row_error(
            "blend_beside_keep",
            "~ can't blend into a zone left as is across the seam.",
            row_index,
            last.column + last.count - 1,
        )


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


def _blends(start: Letter, end: Letter, n: int) -> list[Cell]:
    return [Blend(start.color, end.color, Fraction(j, n + 1)) for j in range(1, n + 1)]


def _fill(tokens: tuple[Token, ...], sizes: list[int]) -> list[Cell]:
    """Lay out tokens that start with a zone, giving each gap its size."""
    gap_sizes = iter(sizes)
    cells: list[Cell] = []
    for i, token in enumerate(tokens):
        if isinstance(token, Gap):
            n = next(gap_sizes)
            if token.kind == "-":
                cells.extend([cells[-1]] * n)
            else:
                before, after = tokens[i - 1], tokens[i + 1]
                assert isinstance(before, Letter)
                assert isinstance(after, Letter)
                cells.extend(_blends(before, after, n))
        else:
            cells.extend([_cell(token)] * _zones(token))
    return cells


def fit_pixels_row(
    tokens: tuple[Token, ...], width: int, layout: Layout, *, row_index: int
) -> tuple[Cell, ...]:
    """Fit one tokenized `pixels` row to `width` zones.

    Args:
        tokens: The row's tokens, from `tokenize_row`.
        width: The number of zones in the row, at least 1.
        layout: `linear` or `loop`.
        row_index: The row's index, for errors.

    Returns:
        Exactly `width` cells.

    Raises:
        NotationError: `seam_gap_on_linear`, or on a loop a seam rule of
            SPEC.md section 5.1 (`blend_needs_letters`, `blend_beside_keep`,
            `dash_needs_zone` or `nothing_to_repeat`).
        FitError: `row_too_long` or `row_too_short`.
    """
    if layout == "linear":
        _check_linear_seams(tokens, row_index)
    else:
        _check_loop_seams(tokens, row_index)
    star = isinstance(tokens[-1], Star)
    body = tokens[:-1] if star else tokens
    fixed = sum(_zones(token) for token in body)
    leftover = width - fixed
    if leftover < 0:
        raise _length_error("row_too_long", fixed, width, row_index, "is too long")
    if star:
        return _repeat(body, width)
    # Only a loop gets this far with a seam gap: a leading - or ~ run, or a
    # trailing ~ run. The seam checks guarantee the letters these runs need.
    first, last = body[0], body[-1]
    lead = first if isinstance(first, Gap) else None
    trail = (
        last if isinstance(last, Gap) and last.kind == "~" and len(body) > 1 else None
    )
    inner = body[1 if lead else 0 : len(body) - 1 if trail else len(body)]
    a = trail.count if trail else 0
    b = lead.count if lead and lead.kind == "~" else 0
    weights = [gap.count for gap in inner if isinstance(gap, Gap)]
    if lead:
        weights.insert(0, lead.count if lead.kind == "-" else a + b)
    elif a:
        weights.append(a)
    if not weights and leftover > 0:
        raise _length_error("row_too_short", fixed, width, row_index, "is too short")
    sizes = largest_remainder(leftover, weights)
    letters = [token for token in body if isinstance(token, Letter)]
    head: list[Cell] = []
    tail: list[Cell] = []
    if lead and lead.kind == "-":
        head = [letters[-1].color] * sizes.pop(0)
    elif a or b:
        n = sizes.pop(0) if b else sizes.pop()
        seam = _blends(letters[-1], letters[0], n)
        nt = largest_remainder(n, [a, b])[0]
        tail, head = seam[:nt], seam[nt:]
    return tuple(head + _fill(inner, sizes) + tail)


def _fit_pixels(
    form: PixelsForm, width: int, height: int, layout: Layout
) -> tuple[tuple[Cell, ...], ...]:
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


def _fit_colors(
    form: ColorsForm, width: int, height: int
) -> tuple[tuple[Cell, ...], ...]:
    expected, actual = width * height, len(form.colors)
    if actual != expected:
        raise FitError(
            "wrong_color_count",
            f"The pattern has {actual} colors and the dimensions need {expected}.",
            field="colors",
            placeholders={"expected": expected, "actual": actual},
        )
    cells = [None if c is Special.USE_CURRENT else c for c in form.colors]
    return tuple(tuple(cells[r * width : (r + 1) * width]) for r in range(height))


def _gradient_row(
    stops: tuple[WorkingColor | Special, ...], width: int, layout: Layout
) -> tuple[Cell, ...]:
    """Lay out a gradient (SPEC.md section 6.2), with stop k at k / span."""
    count = len(stops)
    if count == 1:
        return (stops[0],) * width
    cells: list[Cell] = []
    for i in range(width):
        if layout == "linear":
            span = count - 1
            p = Fraction(i, width - 1) if width > 1 else Fraction(0)
        else:
            span = count
            p = Fraction(i, width)
        # p × span is where p sits counted in stops, so its whole part is the
        # stop before p and its fraction is t between that stop and the next.
        x = p * span
        k = math.floor(x)
        t = x - k
        cells.append(stops[k] if t == 0 else Blend(stops[k], stops[(k + 1) % count], t))
    return tuple(cells)


def _covers(segment: Segment, midpoint: Fraction) -> bool:
    if segment.start < segment.end:
        return segment.start <= midpoint < segment.end
    return midpoint >= segment.start or midpoint < segment.end


def _segments_row(
    segments: tuple[Segment, ...], width: int, layout: Layout
) -> tuple[Cell, ...]:
    """Lay out segments (SPEC.md section 6.3); later segments win."""
    if layout == "linear":
        for segment in segments:
            if segment.start > segment.end:
                raise invalid_segment(
                    segment.index, "wraps across the seam, which only a loop has"
                )
    cells: list[Cell] = []
    for i in range(width):
        midpoint = Fraction(2 * i + 1, 2 * width) * 100
        cell: Cell = Special.TURN_OFF
        for segment in segments:
            if _covers(segment, midpoint):
                color = segment.color
                cell = None if color is Special.USE_CURRENT else color
        cells.append(cell)
    return tuple(cells)


def fit(
    pattern: "Pattern", width: int, height: int, layout: Layout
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
        NotationError: A seam rule of SPEC.md section 5.1, or a segment that
            wraps on a linear layout (`invalid_segment`).
        FitError: A row count, a color count, or a row, that doesn't fit.
    """
    form = pattern._form  # pyright: ignore[reportPrivateUsage]
    if isinstance(form, PixelsForm):
        return _fit_pixels(form, width, height, layout)
    if isinstance(form, ColorsForm):
        return _fit_colors(form, width, height)
    if isinstance(form, GradientForm):
        row = _gradient_row(form.stops, width, layout)
    else:
        row = _segments_row(form.segments, width, layout)
    return (row,) * height
