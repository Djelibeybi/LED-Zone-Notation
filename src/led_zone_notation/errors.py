"""Error types raised by the library.

Every error carries a stable snake_case ``code`` and the values its message
used, so callers can translate or localize it.
"""

from collections.abc import Iterable, Mapping
from typing import Self, cast

# The most characters of a user value that a message or placeholder shows.
_SHOWN = 60
_ELLIPSIS = "..."


def _repr_upto(value: object, room: int) -> str:
    """Return `repr(value)`, or any text longer than `room` when it is longer.

    Lists, tuples and dicts are written item by item and stop once they pass
    `room`, so a huge or deeply nested value costs no more than a short one.
    An integer too long to write out is described instead.
    """
    room = max(room, 0)
    if isinstance(value, str):
        return repr(value[: room + 1])
    if isinstance(value, int) and value.bit_length() > 4 * _SHOWN:
        return f"<integer of {value.bit_length()} bits>"
    if type(value) is dict:
        pairs = cast("dict[object, object]", value).items()
        return _joined("{", pairs, "}", room, pair=True)
    if type(value) is list:
        return _joined("[", cast("list[object]", value), "]", room)
    if type(value) is tuple:
        items = cast("tuple[object, ...]", value)
        return _joined("(", items, ",)" if len(items) == 1 else ")", room)
    try:
        return repr(value)
    except Exception:  # a user object whose repr fails, or recurses too deeply
        return f"<{type(value).__name__}>"


def _joined(
    opening: str,
    items: Iterable[object],
    closing: str,
    room: int,
    *,
    pair: bool = False,
) -> str:
    out = opening
    for i, item in enumerate(items):
        if len(out) > room:
            return out
        if i:
            out += ", "
        if pair:
            key, value = cast("tuple[object, object]", item)
            out += _repr_upto(key, room - len(out)) + ": "
            out += _repr_upto(value, room - len(out))
        else:
            out += _repr_upto(item, room - len(out))
    return out + closing


def _cut(text: str) -> str:
    if len(text) <= _SHOWN:
        return text
    return text[: _SHOWN - len(_ELLIPSIS)] + _ELLIPSIS


def shown(value: object) -> str:
    """Return `repr(value)` for a message, cut to at most 60 characters."""
    return _cut(_repr_upto(value, _SHOWN))


def shown_text(value: object) -> str:
    """Return `str(value)` for a placeholder, cut to at most 60 characters.

    A string is shown as itself, and any other value as `shown` writes it.
    """
    return _cut(value[: _SHOWN + 1]) if isinstance(value, str) else shown(value)


class ZoneNotationError(ValueError):
    """Base class for every error raised for a bad request or a bad fit.

    Attributes:
        code: Stable snake_case identifier of the error.
        field: The request field concerned (``pixels``, ``palette``,
            ``colors``, ``gradient``, ``segments``, ``dimensions``), or None.
        row: Row index counted from 0, or None.
        column: Column or entry index counted from 0, or None.
        key: The palette key or field name concerned, or None.
        placeholders: The values used in the message, each as a string.
    """

    code: str
    field: str | None
    row: int | None
    column: int | None
    key: str | None
    placeholders: dict[str, str]

    def __init__(
        self,
        code: str,
        message: str,
        *,
        field: str | None = None,
        row: int | None = None,
        column: int | None = None,
        key: str | None = None,
        placeholders: Mapping[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.field = field
        self.row = row
        self.column = column
        self.key = key
        self.placeholders = {
            name: shown_text(value) for name, value in (placeholders or {}).items()
        }

    def __reduce__(self) -> tuple[object, ...]:
        """Support `copy`, `deepcopy` and `pickle`, keeping every attribute."""
        return (_restore, (type(self), self.args, dict(self.__dict__)))

    def with_note(self, note: str) -> Self:
        """Return a copy of this error with ``note`` appended to the message."""
        return type(self)(
            self.code,
            f"{self} {note}",
            field=self.field,
            row=self.row,
            column=self.column,
            key=self.key,
            placeholders=self.placeholders,
        )


def _restore(
    cls: type[ZoneNotationError], args: tuple[object, ...], state: dict[str, object]
) -> ZoneNotationError:
    """Rebuild an error from `ZoneNotationError.__reduce__`."""
    error = cls.__new__(cls)
    error.args = args
    error.__dict__.update(state)
    return error


class NotationError(ZoneNotationError):
    """Bad syntax or structure in a request, its forms or the dimensions."""


class ColorError(ZoneNotationError):
    """A color that is unknown, ambiguous, invalid or out of range."""


class FitError(ZoneNotationError):
    """A pattern that does not fit the dimensions."""
