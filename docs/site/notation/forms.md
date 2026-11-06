# Forms

A request is a mapping, such as a YAML document or a JSON object. It holds
exactly one **form**, which says how the colors are laid out:

| Form | Fields | Use it for |
|---|---|---|
| pixels | `pixels` and `palette` | Drawing the light as text, one string per row. |
| colors | `colors` | Giving every zone its own color, in zone order. |
| gradient | `gradient` | Spreading one or more colors evenly across each row. |
| segments | `segments` | Painting spans of each row, given in percent. |

A request may also carry `notation_version`. Any other top-level field is
`unknown_field`. Every error code in these pages is listed on the
[Errors](../errors.md) page. The normative rules are in
[SPEC.md section 2](../spec.md).

## Reading a request

`ZoneNotation` is a reader configured with a working model, `hsbk` or `rgb`
(see [Models and conversions](../colors/models.md)). Its `parse` method checks
the request and converts every color into the working model. It doesn't need
the dimensions of the light: those come later, when the pattern is fitted.

```python
>>> from led_zone_notation import ZoneNotation
>>> zn = ZoneNotation("rgb")
>>> pattern = zn.parse({"gradient": ["red", "blue"]})
>>> pattern.notation_version
'1.0'
>>> pattern.working
'rgb'

```

The model options are keyword arguments: `rgb_white_kelvin` (default 6500),
`white_kelvin` (4000), `cold_white_kelvin` (6500) and `warm_white_kelvin`
(2700). Each is a whole number of kelvin from 1000 to 10000, and
`rgb_white_kelvin` must be at least 1904. A bad `color_type` or option raises
a plain `ValueError`, because it is a mistake in the program, not in a
pattern.

The `Pattern` that `parse` returns is immutable, so you can parse a request
once and fit it to many lights.

## `pixels` with `palette`

```yaml
--8<-- "docs/site/examples/pixels-form.yaml:request"
```

![R~~~G~~~B on 9 zones: red to lime to blue](../examples/pixels-form.svg)

Each string in `pixels` is one row of the light, from the top. Each character
is a palette key or an operator. See [Operators](operators.md) for what each
character does.

Palette keys are exactly one character (one Unicode code point). They can't be
one of the operators `-`, `~`, `/`, `*` or `?`, or a space. A key that breaks
either rule is `invalid_palette_key`. An emoji followed by a variation
selector, such as `🎃️`, looks like one character but is two code points, so
it isn't a valid key. Write the emoji without the variation selector instead.

Each palette value is any color from [Input forms](../colors/inputs.md). A key
whose value is `use_current` behaves exactly like `?`.

`pixels` without `palette` is `pixels_without_palette`, and `palette` without
`pixels` is `palette_without_pixels`.

## `colors`

```yaml
--8<-- "docs/site/examples/colors-keep.yaml:request"
```

![Four zones: red, red, one left as it is, blue](../examples/colors-keep.svg)

One color per zone, in zone order: row 0 from left to right, then row 1, and
so on. The number of colors must equal the number of zones, which is checked
when the pattern is fitted (`wrong_color_count`). `use_current` is a
special value rather than a color: it leaves its zone as it is, the same as
`?` in `pixels`.

## `gradient`

```yaml
--8<-- "docs/site/examples/gradient-yellow.yaml:request"
```

![A gradient from red through yellow to blue on 7 zones](../examples/gradient-yellow.svg)

One or more stops, spread evenly across each row from left to right. An empty
gradient is `empty_gradient`. A stop can be `turn_off`, but not
`use_current`, which is `keep_in_gradient`: a gradient has nothing to blend a
zone left as is with.

## `segments`

```yaml
--8<-- "docs/site/examples/segments-mixed.yaml:request"
```

![Two segments: two red zones, then two blue](../examples/segments-mixed.svg)

Each segment covers a span of each row, in percent, and has a color in one of
two shapes:

- a `color` key holding any color, as in the first segment above; or
- the color's own dict keys, written inline next to `start` and `end`, as in
  the second segment.

A segment can't mix the two shapes. `start` and `end` are numbers from 0 to
100, and must differ. A segment that breaks one of these rules, or that isn't
an object, is `invalid_segment`, with `column` set to the segment's index.

Later segments win where they overlap, and columns outside every segment are
turned off. A segment's color can be `use_current`, which leaves its columns
as they are. An empty list of segments is accepted, and turns every zone off.

`start` greater than `end` is a segment that wraps round the seam of a loop,
such as `{start: 90, end: 10}`. It is accepted when the request is parsed, and
is `invalid_segment` only when the pattern is fitted to a linear layout. See
[Loops](loops.md).

Bounds are compared as exact values, so `0.1` is the exact value of the binary
floating-point number, not one tenth.

## `notation_version`

```yaml
--8<-- "docs/site/examples/version-form.yaml:request"
```

![A red to blue gradient on 5 zones](../examples/version-form.svg)

`notation_version` is optional. When it is absent, the request is version
`"1.0"`. When it is present, it must be a string of the form
`<major>.<minor>`, each part one to nine ASCII digits, or it is
`invalid_notation_version`.

- A different major version, such as `"2.0"`, is `unsupported_notation_version`.
  The error names both the declared version and the one the reader supports.
- A newer minor version in the same major version, such as `"1.4"`, is
  accepted. Minor versions only add to the notation, so a pattern that doesn't
  use the additions still works. If it does use something this reader doesn't
  know, it fails with the usual error for that mistake, and the message notes
  that the pattern declares a newer minor version than the reader supports.

The version is checked right after the request is known to be a mapping, and
before any other field. A bad or unsupported version is therefore reported
ahead of an unknown field or a mistake in a form.
