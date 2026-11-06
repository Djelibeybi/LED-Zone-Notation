# Operators

A `pixels` row is read one character at a time, from left to right. Each
character is a palette key (a **letter**) or one of the operators below. A run
of `-` or `~` is a **gap**: it stretches to fill the row when the pattern is
fitted. The normative rules are in [SPEC.md section 3](../spec.md).

Each row is checked when the request is parsed, and the first broken rule is
the error. Checks that depend on the layout, around a seam gap, wait until
the row is fitted: see [Loops](loops.md#loop-only-errors). Errors in a row
have `field` set to `pixels` and `row` set to the row's index. All of them
except `empty_row`, which is about the whole row, also have `column` set to
the character at fault. Rows and columns are counted from 0.

| Character | Name | Meaning |
|---|---|---|
| a palette key | letter | One zone of that key's color. |
| `/` | fixed width | Gives the letter before it a fixed width. |
| `-` | repeat | Repeats the zone before it, and stretches. |
| `~` | blend | Blends from the letter before it to the letter after it, and stretches. |
| `*` | repeat row | Repeats the row so far until the row is full. |
| `?` | keep | One zone left as it is. |

## Letters

```yaml
--8<-- "docs/site/examples/letters.yaml:request"
```

![Three zones: red, lime and blue](../examples/letters.svg)

Each letter is one zone of its color, so this row is exactly three zones. A
letter whose value is `turn_off` is a zone turned off, and a letter whose value
is `use_current` is a keep, the same as `?`.

Errors:

- `empty_row`: the row is an empty string.
- `unknown_palette_key`: a character that is neither a palette key nor an
  operator, such as `X` in `RXB`. `key` is the character. A space is never a
  palette key.

## `/` fixed width

```yaml
--8<-- "docs/site/examples/fixed-width.yaml:request"
```

![R//G/B on 4 zones](../examples/fixed-width.svg)

A letter followed by n slashes is exactly n zones wide. This row is R, R, G,
B: four zones, none of which stretch.

Errors:

- `slash_needs_letter`: a `/` that doesn't follow a letter or another `/`,
  such as `?/`, `-/` or `/` at the start of a row.

## `-` repeat

```yaml
--8<-- "docs/site/examples/repeat-stretch.yaml:request"
```

![R--B on 6 zones](../examples/repeat-stretch.svg)

A `-` gap repeats the zone before it and stretches to fill the row: the
letter's color after a letter, or leave as is after `?`. On 6 zones this row
is R, R, R, R, R, B.

A `-` at the start of a row is a seam gap. On a linear layout it is
`seam_gap_on_linear`, raised when the row is fitted. A loop allows it, and it
repeats the row's last letter, skipping any `?` after it. See
[Loops](loops.md) for the loop-only rules.

Errors:

- `dash_needs_zone`: a `-` straight after a `~`, such as `R~-B`. A blend
  can't be repeated. After a `~` run that starts the row, as in `~-R`, this is
  checked when the row is fitted to a loop.
- On a loop only, raised when the row is fitted: `dash_needs_zone` for a
  leading `-` in a row that ends with `~`, such as `-R~`, and
  `nothing_to_repeat` for a leading `-` in a row with no letter, such as
  `-?`. See [Loops](loops.md#loop-only-errors).

## `~` blend

```yaml
--8<-- "docs/site/examples/blend.yaml:request"
```

![R~~~B on 5 zones](../examples/blend.svg)

A `~` gap blends from the letter before it to the letter after it, and
stretches to fill the row. R and B are their own zones either side of the
blend. See [Fitting](fitting.md) for where each blended zone falls.

A `~` run at the start or the end of a row is a seam gap. On a linear layout
it is `seam_gap_on_linear`, raised when the row is fitted. A loop allows it,
and it blends round the seam from the row's last letter to its first. See
[Loops](loops.md) for the loop-only rules.

Errors:

- `blend_beside_keep`: a `?`, or a key whose value is `use_current`, next to a
  `~`, such as `R~?`. There is nothing to blend with. The error points at the
  `~` that touches it.
- `blend_needs_letters`: a `~` straight after a `-`, such as `R-~B`.
- On a loop only, raised when the row is fitted: `blend_needs_letters` for a
  row with `~` but no letter, such as `~~`, or a leading `~` after a `-`
  across the seam, such as `~RG-`; and `blend_beside_keep` for a seam gap
  that touches a `?` across the seam, such as `~RG?` or `?R~`. See
  [Loops](loops.md#loop-only-errors).

A `-`, `/` or `*` after a `~` run fails by that character's own rule.

## `*` repeat row

```yaml
--8<-- "docs/site/examples/repeat-row.yaml:request"
```

![RG//* on 7 zones](../examples/repeat-row.svg)

`*` repeats everything before it until the row is full, and cuts the last
repeat short. On 7 zones this row is R, G, G, R, G, G, R.

Errors, checked in this order:

- `star_not_last`: `*` isn't the last character of the row, such as `R*G`.
- `stretch_before_star`: the row has a `-` or `~` gap before the `*`, such as
  `R-G*`. A row that repeats has no leftover zones to stretch into.
- `nothing_to_repeat`: there is no zone before the `*`, as in a row that is
  just `*`.

## `?` keep

```yaml
--8<-- "docs/site/examples/keep-pair.yaml:request"
```

![R??B on 4 zones: two zones left as they are](../examples/keep-pair.svg)

`?` is one zone that the pattern leaves as it is. Its output is `null`
(`None` in Python). A palette key whose value is `use_current` does the same.
`?` can be followed by `-` to leave a stretch of zones as they are:
`?--B`.

Errors:

- `slash_needs_letter`: `?` can't have a fixed width, so `?/` is an error.
- `blend_beside_keep`: `?` can't sit next to a `~`.
