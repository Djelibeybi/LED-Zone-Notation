# Fitting

A pattern doesn't know how many zones it will fill. **Fitting** gives every
row exactly as many zones as the light is wide. It uses whole numbers only, so
every reader, in any language, lays a row out the same way. The normative rules
are in [SPEC.md section 4](../spec.md).

This page covers a `pixels` row on a `linear` layout, where the last zone is
far from the first, as on a strip. [Loops](loops.md) covers the `loop` layout.

## Dimensions

The size of a light is written `WxH`, width then height: `82x1` is a strip of
82 zones, `25x2` is two rings of 25 zones and `8x8` is a matrix. The separator
is `x`, `X` or `×`. Both parts are whole numbers of at least 1, written in
ASCII digits with no sign and no spaces. Anything else is `invalid_dimensions`.
The Python library also accepts a pair of integers, such as `(8, 8)`. A width
or height above `sys.maxsize`, which can't be the length of a Python sequence,
is `invalid_dimensions` too.

The number of strings in `pixels` must equal the height, or the pattern is
`row_count_mismatch`. The error has the placeholders `expected` (the height)
and `actual` (the number of rows). Rows are then fitted from the top, each one
on its own.

## Fixed zones and leftover

Some characters always take the same number of zones. These are the **fixed
zones** of a row:

- a plain letter is 1 zone;
- a letter followed by n `/` is n zones;
- `?`, and a key whose value is `use_current`, is 1 zone.

`-` and `~` gaps have no fixed size. The **leftover** is the width minus the
fixed zones, and the gaps share it between them.

```yaml
--8<-- "docs/site/examples/repeat-two-gaps.yaml:request"
```

This row has 3 fixed zones. On a strip of 16, the leftover is 13.

## Sharing the leftover

Each gap's weight is its number of characters. Here the first gap (`--`) has
weight 2 and the second (`----`) has weight 4, so the weights add up to 6.
Each gap's exact share of 13 is its weight over 6:

| Gap | Weight | Exact share | Whole part | Remainder |
|---|---|---|---|---|
| `--` | 2 | 13 × 2 ÷ 6 = 4⅓ | 4 | 2 of 6 |
| `----` | 4 | 13 × 4 ÷ 6 = 8⅔ | 8 | 4 of 6 |

The whole parts add up to 12, so 1 zone is left over. It goes to the gap with
the largest remainder, which is the second. This is **largest remainder**
rounding. The gaps get 4 and 9 zones, and the 16 zones are:

![R--B----G on 16 zones: five red, ten blue and one lime](../examples/repeat-two-gaps.svg)

That is R × 5, B × 10 and G × 1: each letter plus its gap. The sizes always add
up to exactly the leftover.

### Ties

When two gaps have the same remainder, the **leftmost** gap wins.

```yaml
--8<-- "docs/site/examples/tie-short.yaml:request"
```

On 4 zones, the leftover is 1 and both gaps have the same remainder, so the
first gap gets the zone:

![R-G-B on 4 zones: red, red, lime, blue](../examples/tie-short.svg)

On 5 zones the leftover is 2, each gap gets 1, and there is no tie to break:

![R-G-B on 5 zones: red, red, lime, lime, blue](../examples/tie-none.svg)

### Zero-zone gaps

A gap can get no zones at all. That is not an error: the letters on either
side simply sit next to each other.

```yaml
--8<-- "docs/site/examples/repeat-zero.yaml:request"
```

On 2 zones the leftover is 0, so the row is red then blue:

![R--B on 2 zones: red, then blue](../examples/repeat-zero.svg)

## Fixed rows

A row with no gap has no leftover to share, so it must be exactly as long as
its fixed zones. A row with fewer fixed zones than the width is
`row_too_short`, and a row with more is `row_too_long`. Both errors have the
placeholders `row`, `needed` (the fixed zones) and `width`.

```yaml
--8<-- "docs/site/examples/fixed-row.yaml:request"
```

![R//G// on 4 zones: two red, two lime](../examples/fixed-row.svg)

This row is exactly 4 zones, so it fits only a width of 4. On a width of 5 it
is `row_too_short`, and on a width of 3 it is `row_too_long`. A row with gaps
can still be `row_too_long` when its fixed zones alone are wider than the
light.

## `*` repeats the row

With a `*` at the end, the zones before it are repeated from the start of the
row until the row is full, and the last repeat is cut short.

```yaml
--8<-- "docs/site/examples/repeat-row.yaml:request"
```

The zones before the `*` are R, G, G. On 7 zones the row is:

![RG//* on 7 zones](../examples/repeat-row.svg)

A row that repeats has no gaps, so it is only `row_too_long` if its zones
before the `*` are wider than the light. Otherwise it always fits.

## Blend positions

A `~` gap of n zones between letters X and Y gives, for j from 1 to n, a zone
that is X blended with Y at j ÷ (n + 1). X and Y are zones of their own on
either side, so the blend never repeats them.

```yaml
--8<-- "docs/site/examples/blend.yaml:request"
```

On 5 zones the gap gets all 3 leftover zones, so n = 3 and the zones sit at
1/4, 2/4 and 3/4 of the way from red to blue:

![R~~~B on 5 zones: red fading to blue](../examples/blend.svg)

The gap's size comes from the same largest remainder sharing as a `-` gap. The
same row on 8 zones has 6 blended zones, from 1/7 to 6/7. The position is an
exact fraction until the blend itself is computed, in the reader's color mode.

A blend can fill zero zones: `R~~B` on 2 zones is R, B.

```yaml
--8<-- "docs/site/examples/blend-zero.yaml:request"
```

![R~~B on 2 zones: red, then blue](../examples/blend-zero.svg)

## Repeat gaps

A `-` gap of n zones repeats the zone before it n times: the letter's color
after a letter, or leave as is after a `?`.

```yaml
--8<-- "docs/site/examples/keep-stretch.yaml:request"
```

On 5 zones this row is four zones left as they are (the hatched dots), then
blue:

![?--B on 5 zones: four zones left as they are, then blue](../examples/keep-stretch.svg)

## Seam gaps are for loops

A row that starts with `-` or `~`, or ends with `~`, has a **seam gap**: a gap
that wraps round from the end of the row to its start. It only makes sense on a
loop, so on a linear layout it is `seam_gap_on_linear`. The error points at the
first character of the run, and if a row has a seam run at both ends it points
at the leading one, at column 0. See [Loops](loops.md) for what a seam gap does
on a loop.

## Errors

These errors are raised when the pattern is fitted, not when it is parsed.

| Code | When |
|---|---|
| `invalid_dimensions` | The dimensions aren't `WxH`, or a part is below 1 or above `sys.maxsize`. |
| `row_count_mismatch` | The number of `pixels` rows isn't the height. |
| `row_too_long` | The fixed zones, or the zones before a `*`, are wider than the light. |
| `row_too_short` | A row with no gap has fewer fixed zones than the width. |
| `seam_gap_on_linear` | A row starts with `-` or `~`, or ends with `~`, on a linear layout. |
