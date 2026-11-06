# Errors

Every problem the library finds in a request raises a subclass of
`ZoneNotationError`. Each error has a stable `code`, so you can branch on it,
translate it or show your own message. The full rules are in
[SPEC.md section 10](https://github.com/Djelibeybi/LED-Zone-Notation/blob/main/SPEC.md#10-errors).

## Class hierarchy

```text
ValueError
└── ZoneNotationError
    ├── NotationError
    ├── ColorError
    └── FitError
```

- `ZoneNotationError` is the base class. It is also a `ValueError`, so existing
  `except ValueError` handlers keep working.
- `NotationError`: bad syntax or structure in the request, `pixels`,
  `gradient`, `segments` or the dimensions.
- `ColorError`: a color that is unknown, ambiguous, invalid or out of range.
- `FitError`: a pattern that doesn't fit the dimensions.

Catch `ZoneNotationError` to handle all three.

## Attributes

| Attribute | Type | Meaning |
|---|---|---|
| `code` | `str` | A stable snake_case identifier from the table below. |
| `field` | `str \| None` | `pixels`, `palette`, `colors`, `gradient`, `segments`, `dimensions`, or `None`. |
| `row` | `int \| None` | A row index counted from 0, or `None`. |
| `column` | `int \| None` | A column index, or the index of an entry in `colors`, `gradient` or `segments`, counted from 0, or `None`. |
| `key` | `str \| None` | The palette key or field name concerned, or `None`. |
| `placeholders` | `dict[str, str]` | The values used in the message. Every value is a string. |

`str(err)` is the English message. The exact text of the message and of the
placeholder values is informative: don't parse it.

`err.with_note(note)` returns a new error of the same class with the same
attributes and the message `"<message> <note>"`. It doesn't change `err`.

```python
from led_zone_notation import NotationError

err = NotationError("unknown_field", "Unknown field 'sparkle'.", key="sparkle")
noted = err.with_note("This pattern declares notation 1.3; this reader supports 1.0.")
assert str(noted) == (
    "Unknown field 'sparkle'. "
    "This pattern declares notation 1.3; this reader supports 1.0."
)
assert noted.code == "unknown_field"
```

## Error codes

Stage is when the library can raise the error: at **parse** time, or at
**output** time when it knows the dimensions.

| Code | Class | Stage | Field | Row, column, key | Placeholders | Example message |
|---|---|---|---|---|---|---|
| `invalid_request` | `NotationError` | parse | `None`, or the form field with the wrong type | none | `expected` | The request must be a mapping. |
| `no_form` | `NotationError` | parse | `None` | none | none | The request has no form. |
| `multiple_forms` | `NotationError` | parse | `None` | none | `forms` | The request has more than one form: colors, gradient. |
| `unknown_field` | `NotationError` | parse | `None` | key: the field | `field` | Unknown field 'sparkle'. |
| `pixels_without_palette` | `NotationError` | parse | `pixels` | none | none | `pixels` needs a `palette`. |
| `palette_without_pixels` | `NotationError` | parse | `palette` | none | none | `palette` needs `pixels`. |
| `invalid_notation_version` | `NotationError` | parse | `None` | none | `declared` | Invalid notation_version 'one'. |
| `unsupported_notation_version` | `NotationError` | parse | `None` | none | `declared`, `supported` | This pattern declares notation 2.0; this reader supports 1.x. |
| `invalid_palette_key` | `NotationError` | parse | `palette` | key | `key` | Palette key 'ab' isn't a single character. |
| `unknown_palette_key` | `NotationError` | parse | `pixels` | row, column, key | `row`, `column`, `key` | Row 1, column 4: no palette key 'q'. |
| `empty_row` | `NotationError` | parse | `pixels` | row | `row` | Row 2 is empty. |
| `slash_needs_letter` | `NotationError` | parse | `pixels` | row, column | `row`, `column` | Row 0, column 3: `/` must be followed by a letter. |
| `dash_needs_zone` | `NotationError` | parse or output | `pixels` | row, column | `row`, `column` | Row 0, column 0: `-` needs a zone before it. |
| `blend_needs_letters` | `NotationError` | parse or output | `pixels` | row, column | `row`, `column` | Row 0, column 2: `~` needs a color on each side. |
| `blend_beside_keep` | `NotationError` | parse or output | `pixels` | row, column | `row`, `column` | Row 0, column 2: `~` can't sit beside `.`. |
| `star_not_last` | `NotationError` | parse | `pixels` | row, column | `row`, `column` | Row 0, column 2: `*` must be last in its row. |
| `stretch_before_star` | `NotationError` | parse | `pixels` | row, column | `row`, `column` | Row 0, column 1: a stretch can't come before `*`. |
| `seam_gap_on_linear` | `NotationError` | output | `pixels` | row, column | `row`, `column` | Row 0, column 3: a seam gap needs a loop. |
| `nothing_to_repeat` | `NotationError` | parse or output | `pixels` | row, column | `row`, `column` | Row 0, column 0: nothing to repeat. |
| `empty_gradient` | `NotationError` | parse | `gradient` | none | none | The gradient has no colors. |
| `keep_in_gradient` | `NotationError` | parse | `gradient` | column | `index` | Gradient stop 1 can't be `.`. |
| `invalid_segment` | `NotationError` | parse or output | `segments` | column | `index` | Segment 2 has bounds that aren't valid. |
| `invalid_dimensions` | `NotationError` | output | `dimensions` | none | `dimensions` | The dimensions (0, 5) aren't valid. |
| `invalid_color` | `ColorError` | parse | where the color is | key or column | `value`, `component` | Can't read 'xyz' as a color. |
| `unknown_color` | `ColorError` | parse | where the color is | key or column | `value` | Unknown color name 'chartruse'. |
| `ambiguous_color` | `ColorError` | parse | where the color is | key or column | `value` | 'abc' could be more than one color. |
| `out_of_range` | `ColorError` | parse | where the color is | key or column | `component`, `value`, `min`, `max` | Saturation 120 is outside 0 to 100. |
| `conflicting_brightness` | `ColorError` | parse | where the color is | key or column | none | The color gives brightness twice. |
| `row_count_mismatch` | `FitError` | output | `pixels` | none | `expected`, `actual` | Expected 3 rows but got 2. |
| `row_too_long` | `FitError` | output | `pixels` | row | `row`, `needed`, `width` | Row 2 needs 30 zones but has 25. |
| `row_too_short` | `FitError` | output | `pixels` | row | `row`, `needed`, `width` | Row 2 needs 10 zones but has 8. |
| `wrong_color_count` | `FitError` | output | `colors` | none | `expected`, `actual` | Expected 8 colors but got 6. |

Notes:

- The example messages show the idea. The wording in a given release may
  differ, and only `code` is stable.
- Where a color is in a request decides its location attributes. In the
  palette, `key` is the palette key. In `colors`, `gradient` and `segments`,
  `column` is the entry's index in its array.
- For `invalid_color`, `component` is the component at fault, or the empty
  string when the color as a whole is at fault.
- For `row_too_long` and `row_too_short`, `needed` is the number of fixed zones
  in the row.
- On a loop, `blend_needs_letters`, `blend_beside_keep`, `dash_needs_zone`
  and `nothing_to_repeat` can also be raised at output, for a row with a seam
  gap. See [Loops](notation/loops.md#loop-only-errors).
- NaN or infinity in a segment bound is `invalid_segment`. `out_of_range` is
  only for color components.

## First error wins

When a request has several problems, the library reports one, always the same
one for the same input. It checks in this order:

1. The request structure: `invalid_request`, then `invalid_notation_version`,
   then `unsupported_notation_version`, then `unknown_field`, then the form
   count (`no_form`, `multiple_forms`, `pixels_without_palette`,
   `palette_without_pixels`), then the form field types (`invalid_request`).
2. The palette, in its own key order, each key before its value.
3. Rows from top to bottom, and within a row, columns from left to right.
4. `colors` entries, `gradient` stops or segments, in order.
5. At output: the dimensions, then the row count (`pixels`) or the color count
   (`colors`), then rows from top to bottom, then segments in order.

## Newer minor versions

A reader accepts a request that declares a newer minor version than it
supports, as long as the major version matches. Anything it doesn't recognize
then fails with the usual code, and the message ends with a note that the
pattern declares a newer minor version. The note is added with `with_note`, so
the code, attributes and class are unchanged. See
[SPEC.md section 9](https://github.com/Djelibeybi/LED-Zone-Notation/blob/main/SPEC.md#9-versioning).

## Using errors in Home Assistant

The `code` and `placeholders` map straight onto Home Assistant's translation
system. Put one entry per code under `exceptions` in `strings.json`, using the
placeholders as `{name}` fields, and raise a `ServiceValidationError`:

```python
from homeassistant.exceptions import ServiceValidationError
from led_zone_notation import ZoneNotationError

try:
    ...  # parse or fit a pattern
except ZoneNotationError as err:
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key=err.code,
        translation_placeholders=err.placeholders,
    ) from err
```

```json
{
  "exceptions": {
    "row_too_long": {
      "message": "Row {row} needs {needed} zones but the strip has {width}."
    }
  }
}
```

`translation_placeholders` needs string values, which is why `placeholders`
holds only strings.
