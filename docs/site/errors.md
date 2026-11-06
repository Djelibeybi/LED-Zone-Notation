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
  `except ValueError` handlers still catch it.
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
placeholder values is informative: don't parse it. A value from the request
is cut to at most 60 characters, ending in `...`, wherever a message or a
placeholder shows it, so a huge or deeply nested value still gives a short
error.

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
| `no_form` | `NotationError` | parse | `None` | none | none | The request needs one of pixels with palette, colors, gradient or segments. |
| `multiple_forms` | `NotationError` | parse | `None` | none | `forms` | The request holds more than one form: colors, gradient. |
| `unknown_field` | `NotationError` | parse | `None` | key: the field | `field` | 'sparkle' is not a request field. |
| `pixels_without_palette` | `NotationError` | parse | `pixels` | none | none | pixels needs a palette. |
| `palette_without_pixels` | `NotationError` | parse | `palette` | none | none | palette is only used with pixels. |
| `invalid_notation_version` | `NotationError` | parse | `None` | none | `declared` | notation_version 'v1' must be a string of the form '<major>.<minor>', such as '1.0'. |
| `unsupported_notation_version` | `NotationError` | parse | `None` | none | `declared`, `supported` | Notation 2.0 is not supported; this reader supports 1.0. |
| `invalid_palette_key` | `NotationError` | parse | `palette` | key | `key` | Palette key '-' must be one character that isn't an operator or a space. |
| `unknown_palette_key` | `NotationError` | parse | `pixels` | row, column, key | `row`, `column`, `key` | Row 0, column 1: 'X' is not a palette key or an operator. |
| `empty_row` | `NotationError` | parse | `pixels` | row | `row` | Row 0 is empty. |
| `slash_needs_letter` | `NotationError` | parse | `pixels` | row, column | `row`, `column` | Row 0, column 1: / must follow a letter. |
| `dash_needs_zone` | `NotationError` | parse or output | `pixels` | row, column | `row`, `column` | Row 0, column 2: - must follow a zone, not ~. |
| `blend_needs_letters` | `NotationError` | parse or output | `pixels` | row, column | `row`, `column` | Row 0, column 0: ~ needs a letter before it across the seam, not -. |
| `blend_beside_keep` | `NotationError` | parse or output | `pixels` | row, column | `row`, `column` | Row 0, column 0: ~ can't blend from a zone left as is across the seam. |
| `star_not_last` | `NotationError` | parse | `pixels` | row, column | `row`, `column` | Row 0, column 1: * must be the last character of the row. |
| `stretch_before_star` | `NotationError` | parse | `pixels` | row, column | `row`, `column` | Row 0, column 3: * can't repeat a row that has - or ~ in it. |
| `seam_gap_on_linear` | `NotationError` | output | `pixels` | row, column | `row`, `column` | Row 0, column 0: a row can only start with - or ~, or end with ~, on a loop. |
| `nothing_to_repeat` | `NotationError` | parse or output | `pixels` | row, column | `row`, `column` | Row 0, column 0: - has no letter to repeat. |
| `empty_gradient` | `NotationError` | parse | `gradient` | none | none | A gradient needs at least one stop. |
| `keep_in_gradient` | `NotationError` | parse | `gradient` | column | `index` | Gradient stop 1 is use_current, which a gradient can't blend. |
| `invalid_segment` | `NotationError` | parse or output | `segments` | column | `index` | Segment 0 starts where it ends. |
| `invalid_dimensions` | `NotationError` | output | `dimensions` | none | `dimensions` | Dimensions '0x5' must be WxH, or a pair of whole numbers, each at least 1. |
| `invalid_color` | `ColorError` | parse | where the color is | key or column | `value`, `component` | A hex color is #rgb or #rrggbb. |
| `unknown_color` | `ColorError` | parse | where the color is | key or column | `value` | 'sparkly' is not a color. |
| `ambiguous_color` | `ColorError` | parse | where the color is | key or column | `value` | An array of 3, 4 or 5 numbers is a color; write other colors as a dict. |
| `out_of_range` | `ColorError` | parse | where the color is | key or column | `component`, `value`, `min`, `max` | hue must be from 0 to 360. |
| `conflicting_brightness` | `ColorError` | parse | where the color is | key or column | none | Give brightness or brightness_pct, not both. |
| `row_count_mismatch` | `FitError` | output | `pixels` | none | `expected`, `actual` | The pattern has 2 rows and the height is 3. |
| `row_too_long` | `FitError` | output | `pixels` | row | `row`, `needed`, `width` | Row 0 is too long: it needs 3 zones and the width is 2. |
| `row_too_short` | `FitError` | output | `pixels` | row | `row`, `needed`, `width` | Row 0 is too short: it needs 4 zones and the width is 5. |
| `wrong_color_count` | `FitError` | output | `colors` | none | `expected`, `actual` | The pattern has 3 colors and the dimensions need 4. |

Notes:

- The example messages are the English text the library gives today. The
  wording in a given release may differ, and only `code` is stable.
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
- `describe` checks its zones like a `colors` request at output: the
  dimensions, then `wrong_color_count`, then each color in order. See
  [Previews](previews.md).

## First error wins

When a request has several problems, the library reports one, always the same
one for the same input. A bad argument choice comes first: a `layout`,
`color_mode`, `format` or `image` that isn't one of its choices, or `annotate`
with a PNG, raises a plain `ValueError` before anything in the request or the
zones is looked at. Then
the library checks in this order:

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
