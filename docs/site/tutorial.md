# Tutorial

This tutorial teaches the notation one step at a time. Each example is a
request written as YAML, followed by the zones it produces when it is fitted to
the width shown. The examples use a strip, so the layout is linear.

## One letter

```yaml
pixels: ["R"]
palette: {R: red}
```

`pixels` draws the light as text, one string per row. `palette` says which
color each letter means. A one-letter row is one zone, so on a width of 1:

```text
R
```

Each letter is one zone, so `RGB` is exactly three zones: red, lime and blue.
That row fits only a width of 3.

## A palette

```yaml
pixels: ["RGB"]
palette: {R: red, G: lime, B: blue}
```

A palette key is any one character that isn't an operator (`- ~ / * ?`) or a
space. A palette value is any color the library reads: a name, a hex string, a
dict and more. See [Input forms](colors/inputs.md). A value of `turn_off` makes
a zone that is off, and `use_current` leaves it as it is.

## `-` stretches a color

```yaml
pixels: ["R--B"]
palette: {R: red, B: blue}
```

A row of fixed letters only fits one width. `-` repeats the zone before it, and
stretches to fill whatever is left. On 6 zones:

```text
R R R R R B
```

On 3 zones the same row is `R R B`. Several gaps share the leftover in
proportion to how many `-` each has. See [Fitting](notation/fitting.md) for
exactly how.

```yaml
pixels: ["R--B----G"]
palette: {R: red, B: blue, G: lime}
```

On 16 zones, the second gap is twice as long as the first, so it gets about
twice as many zones:

```text
R R R R R   B B B B B B B B B B   G
```

## `/` sets a width

```yaml
pixels: ["R//G/B"]
palette: {R: red, G: lime, B: blue}
```

A letter followed by n `/` is exactly n zones wide. This row is 4 zones, and
fits only a width of 4:

```text
R R G B
```

Mix `/` with `-` to pin some colors and stretch others. In `R//G--B`, red is
always two zones, and only the green stretches.

## `~` blends

```yaml
pixels: ["R~~~B"]
palette: {R: red, B: blue}
```

A `~` gap fades from the letter before it to the letter after it. On 5 zones,
the three zones between red and blue are a quarter, a half and three quarters
of the way along:

```text
R  R>B at 1/4  R>B at 2/4  R>B at 3/4  B
```

A longer light has more steps. Several `~` gaps in a row make a multi-stop
fade, such as `R~~G~~B`.

## `?` leaves a zone as it is

```yaml
pixels: ["?--B"]
palette: {B: blue}
```

`?` is a zone the pattern doesn't change. Its output is `null` (`None` in
Python). With `-` after it, a whole stretch is left as it is. On 5 zones:

```text
keep keep keep keep B
```

A palette key whose value is `use_current` does the same as `?`.

## `*` repeats the row

```yaml
pixels: ["RG//*"]
palette: {R: red, G: lime}
```

`*` repeats everything before it until the row is full, cutting the last
repeat short. On 7 zones:

```text
R G G R G G R
```

`*` has to be the last character, and a row that repeats can't contain a `-`
or `~` gap.

## Matrices: several rows

```yaml
pixels:
  - "R--B"
  - "B--R"
palette: {R: red, B: blue}
```

Each string is one row, from the top, so the height of the light is the number
of strings. On a `4x2` light:

```text
row 0:  R R R B
row 1:  B B B R
```

Every row is fitted to the same width, on its own. The number of rows must be
the height, or the pattern is `row_count_mismatch`.

## Dimensions

A light's size is written `WxH`, width first: `4x2`, `82x1`, `8x8`. See
[Fitting](notation/fitting.md#dimensions).

## The other forms

`pixels` is one of four forms. A request holds exactly one. See
[Forms](notation/forms.md) for each in full.

`colors` lists one color per zone, in zone order:

```yaml
colors: [red, lime, blue, lime]
```

`gradient` spreads two or more colors evenly across each row. On 5 zones, the
first, middle and last zones are the three stops, and the rest are blends:

```yaml
gradient: [red, lime, blue]
```

`segments` paints spans of each row in percent. Each zone is covered by the
span its midpoint falls in, and later segments win. On 4 zones:

```yaml
segments:
  - {start: 0, end: 50, color: red}
  - {start: 50, end: 100, color: blue}
```

```text
R R B B
```

## Loops

A ring or a cylinder has no far end: its last zone sits next to its first. A
`loop` layout adds seam gaps (a row that starts or ends with `~`) that blend
across that join. See [Loops](notation/loops.md).
