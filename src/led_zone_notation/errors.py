"""Error types raised by the library.

Every error carries a stable snake_case ``code`` and the values its message
used, so callers can translate or localize it.
"""

from collections.abc import Mapping
from typing import Self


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
            name: str(value) for name, value in (placeholders or {}).items()
        }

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


class NotationError(ZoneNotationError):
    """Bad syntax or structure in a request, its forms or the dimensions."""


class ColorError(ZoneNotationError):
    """A color that is unknown, ambiguous, invalid or out of range."""


class FitError(ZoneNotationError):
    """A pattern that does not fit the dimensions."""
