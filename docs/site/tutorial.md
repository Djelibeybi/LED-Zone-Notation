# Tutorial

This tutorial teaches the notation one step at a time. Each example is a
request written as YAML, followed by the zones it produces when it is fitted to
the width shown, drawn by the library's own [previews](previews.md). The dots
are the zones, the text under them is the notation, and the legend names each
letter's color. The examples use a strip, so the layout is `linear`: the ends
of a row are far apart.

## One letter

```yaml
--8<-- "docs/site/examples/one-letter.yaml:request"
```

`pixels` draws the light as text, one string per row. `palette` says which
color each letter means. A one-letter row is one zone, so on a width of 1:

![One red zone](examples/one-letter.svg)

Each letter is one zone, so `RGB` is exactly three zones: red, lime and blue.
That row fits only a width of 3.

## A palette

```yaml
--8<-- "docs/site/examples/letters.yaml:request"
```

![Three zones: red, lime and blue](examples/letters.svg)

A palette key is any one character that isn't an operator (`- ~ / * ?`) or a
space. A palette value is any color the library reads: a name, a hex string, a
dict and more. See [Input forms](colors/inputs.md). A value of `turn_off` makes
a zone that is off, and `use_current` leaves it as it is.

## `-` stretches a color

```yaml
--8<-- "docs/site/examples/repeat-stretch.yaml:request"
```

A row of fixed letters only fits one width. `-` repeats the zone before it, and
stretches to fill whatever is left. On 6 zones:

![R--B on 6 zones: five red zones and one blue](examples/repeat-stretch.svg)

On 3 zones the same row is `R R B`:

![R--B on 3 zones: two red zones and one blue](examples/repeat-narrow.svg)

Several gaps share the leftover in proportion to how many `-` each has. See
[Fitting](notation/fitting.md) for exactly how.

```yaml
--8<-- "docs/site/examples/repeat-two-gaps.yaml:request"
```

On 16 zones, the second gap is twice as long as the first, so it gets about
twice as many zones:

![R--B----G on 16 zones](examples/repeat-two-gaps.svg)

## `/` sets a width

```yaml
--8<-- "docs/site/examples/fixed-width.yaml:request"
```

A letter followed by n `/` is exactly n zones wide. This row is 4 zones, and
fits only a width of 4:

![R//G/B on 4 zones: two red zones, then lime and blue](examples/fixed-width.svg)

Mix `/` with `-` to pin some colors and stretch others. In `R//G--B`, red is
always two zones, and only the green stretches:

```yaml
--8<-- "docs/site/examples/fixed-and-stretch.yaml:request"
```

![R//G--B on 6 zones: two red, three lime and one blue](examples/fixed-and-stretch.svg)

## `~` blends

```yaml
--8<-- "docs/site/examples/blend.yaml:request"
```

A `~` gap fades from the letter before it to the letter after it. On 5 zones,
the three zones between red and blue are a quarter, a half and three quarters
of the way along:

![R~~~B on 5 zones: red fading to blue](examples/blend.svg)

A longer light has more steps. Several `~` gaps in a row make a multi-stop
fade, such as `R~~G~~B`:

```yaml
--8<-- "docs/site/examples/blend-multistop.yaml:request"
```

![R~~G~~B on 9 zones: red to lime to blue](examples/blend-multistop.svg)

## `?` leaves a zone as it is

```yaml
--8<-- "docs/site/examples/keep-stretch.yaml:request"
```

`?` is a zone the pattern doesn't change. Its output is `null` (`None` in
Python). With `-` after it, a whole stretch is left as it is. On 5 zones the
first four zones are hatched dots, which means "left as is":

![?--B on 5 zones: four zones left as they are, then blue](examples/keep-stretch.svg)

A palette key whose value is `use_current` does the same as `?`.

## `*` repeats the row

```yaml
--8<-- "docs/site/examples/repeat-row.yaml:request"
```

`*` repeats everything before it until the row is full, cutting the last
repeat short. On 7 zones:

![RG//* on 7 zones: red, lime, lime, repeated](examples/repeat-row.svg)

`*` has to be the last character, and a row that repeats can't contain a `-`
or `~` gap.

## Dimensions

A light's size is written `WxH`, width first: `4x2`, `82x1`, `8x8`. See
[Fitting](notation/fitting.md#dimensions).

## Matrices: several rows

```yaml
--8<-- "docs/site/examples/matrix-rows.yaml:request"
```

Each string is one row, from the top, so the height of the light is the number
of strings. On a `4x2` light:

![Two rows: R--B above B--R](examples/matrix-rows.svg)

Every row is fitted to the same width, on its own. The number of rows must be
the height, or the pattern is `row_count_mismatch`.

A bigger matrix works the same way. This is the Tile, an `8x4` light, painted
as a Halloween scene in purple and orange. Its palette values are HSBK dicts,
which give a color as hue (0 to 360), saturation and brightness (both 0 to
100) and an optional kelvin for white balance; see
[Models and conversions](colors/models.md). The `~` makes a fade across the
second row:

```yaml
--8<-- "docs/site/examples/tile.yaml:request"
```

![The Tile: four rows of purple and orange on an 8x4 matrix](examples/tile.svg)

## The other forms

`pixels` is one of four forms. A request holds exactly one. See
[Forms](notation/forms.md) for each in full.

`colors` lists one color per zone, in zone order:

```yaml
--8<-- "docs/site/examples/colors-form.yaml:request"
```

![Four zones: red, lime, blue, lime](examples/colors-form.svg)

`gradient` spreads one or more colors evenly across each row. On 5 zones, the
first, middle and last zones are the three stops, and the rest are blends:

```yaml
--8<-- "docs/site/examples/gradient-form.yaml:request"
```

![A gradient from red through lime to blue on 5 zones](examples/gradient-form.svg)

`segments` paints spans of each row in percent. Each zone is covered by the
span its midpoint falls in, and later segments win. On 4 zones:

```yaml
--8<-- "docs/site/examples/segments-form.yaml:request"
```

![Two segments: two red zones, then two blue](examples/segments-form.svg)

## A whole strip

The operators combine. This strip is 24 zones long: a purple run, a fade to
orange, an orange run, and a fade back to purple.

```yaml
--8<-- "docs/site/examples/halloween-strip.yaml:request"
```

![A Halloween strip: purple, a fade to orange, orange, and a fade back](examples/halloween-strip.svg)

## Loops

A ring or a cylinder has no far end: its last zone sits next to its first. A
`loop` layout adds seam gaps (a row that starts or ends with `~`) that blend
across that join. See [Loops](notation/loops.md).
