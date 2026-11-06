# Previews

A preview turns zones back into notation you can read. Give `describe` the
zones that are on a light, or that a pattern outputs, and it writes a
`pixels` and a `palette` that look like them. Use a preview to see what a
light is showing, to show someone a pattern in text, or to learn the
notation from zones you already know.

## Text preview

Take this pattern, which is two rows on an `8x2` light:

```yaml
--8<-- "docs/site/examples/preview-matrix.yaml:request"
```

Its zones, drawn with their notation underneath (see [Annotating](#annotating)):

![An 8x2 light with a red to blue fade above and a red, lime, blue row below](examples/preview-matrix.svg)

Here is the same pattern in Python, and the text preview of its zones:

```python
>>> from led_zone_notation import ZoneNotation
>>> zn = ZoneNotation("hsbk")
>>> pattern = zn.parse({
...     "pixels": ["R~~~~~~B", "R/G/??B-"],
...     "palette": {"R": "red", "G": "lime", "B": "blue"},
... })
>>> preview = pattern.describe(dimensions="8x2", color_mode="rgb")
>>> preview.pixels
('R~~~~~~B', 'RG??B---')
>>> dict(preview.palette)
{'R': '#ff0000', 'B': '#0000ff', 'G': '#00ff00'}

```

`ZoneNotation.describe` takes a `Zones`, or a list with one color per zone in
row-major order. Each color is any [color input](colors/inputs.md), an
`HSBK`, `RGB` or `XY`, or `None` to leave the zone as it is:

```python
>>> zn.describe(["red", "red", None, "blue", "turn_off"], dimensions="5x1",
...             color_mode="rgb").pixels
('R-?BK',)

```

A list needs `dimensions`. A `Zones` carries its own, so `dimensions` is
optional with one; if you give them anyway, they must match the zones, or
`describe` raises `ValueError`:

```python
>>> zones = zn.parse({"colors": ["red", "blue"]}).output(dimensions="2x1")
>>> zn.describe(zones).pixels
('RB',)

```

`Pattern.describe(dimensions=...)` is the same as describing
`pattern.output(dimensions=...)`.

The preview writes one character per zone, so parsing it back at the same
dimensions gives every gap exactly its own length. `preview.to_dict()` is a
request that `parse` reads, and it carries `notation_version`. The palette
values are in `color_mode`: HSBK mappings, `"#rrggbb"` strings for RGB, or xy
mappings. The default is the reader's color mode. A preview is immutable: its
`palette` and the mappings in it are read-only, and `to_dict()` returns plain
dicts. The same zones always give the same preview.

### How zones become characters

Every zone is first converted into the color mode of the `ZoneNotation`,
and closeness is ΔE CIEDE2000 ([SPEC.md section 8.9](spec.md)). "Close"
below means within ΔE 1.0. Each row is read from left to right, from an
**anchor**, the last zone written as a letter.

- **`?`** is a zone left as it is: `None` or `use_current`.
- **Fades.** From an anchor, the preview tries each later zone in turn as the
  end of a fade. A zone close to the anchor isn't an end, and the search goes
  on past it. Any other zone is an end when every zone between it and the
  anchor is close to the color mode's blend of the two, at the same
  positions a `~` gap uses. The search stops at the first zone that isn't an
  end, or at a zone left as it is, and the fade ends on the last end it found.
  If it found one, it writes the `~`s and that zone's letter, and carries on
  from there. Fades don't look across the seam of a loop, so `layout` doesn't change
  the preview.
- **Runs.** A zone close to the anchor is `-`. It is compared with the anchor
  letter, not with the zone before it, so a slow drift can't build up: once the
  drift passes ΔE 1.0, a new letter starts. A fade can't follow `-`, so when a
  fade starts inside a run, the zone it starts on is written as the anchor's
  letter again, as in `R---R~~~B`.
- **Letters.** Any other zone is a letter.
- **`turn_off`** is a letter for black: HSBK
  `{hue: 0, saturation: 0, brightness: 0, kelvin: 3500}`, or `#000000`.

### Fades out of `turn_off`

A fade that starts or ends on `turn_off` doesn't read back as one `~` gap. The
black sits outside the fade, and the first step after it gets its own letter:

```yaml
--8<-- "docs/site/examples/turn-off-fade.yaml:request"
```

![K~~~~R on 6 zones: black, then red at 20, 40, 60 and 80 percent, then red](examples/turn-off-fade.svg)

```python
>>> faded = zn.parse({"pixels": ["K~~~~R"],
...                   "palette": {"K": "turn_off", "R": "red"}})
>>> faded.describe(dimensions="6x1").pixels
('KR~~~r',)

```

In the pattern, the `turn_off` blend is special: it only changes brightness
(see [Models and conversions](colors/models.md)). The preview writes the black
as a concrete color, `K`, and a concrete black blends by the normal rules, not
the `turn_off` blend. Blending black to red the normal way also changes
saturation, so it isn't the dimmed red the zones show. The preview therefore
can't start a fade at `K`: it writes `K`, then a fade from the first dimmed
red (`R`) to the full red (`r`). A fade that ends on `turn_off` mirrors this, with the black last:

```python
>>> faded = zn.parse({"pixels": ["R~~~~K"],
...                   "palette": {"R": "red", "K": "turn_off"}})
>>> faded.describe(dimensions="6x1").pixels
('R~~~rK',)

```

### Merging letter colors

There are 62 keys, so a preview holds at most 62 letter colors. While the
letter colors fit, only identical colors share a key, so two near-identical
colors keep their own keys:

```python
>>> dict(zn.describe(["red", "blue", {"hue": 0.5, "saturation": 100}],
...                  dimensions="3x1", color_mode="rgb").palette)
{'R': '#ff0000', 'B': '#0000ff', 'r': '#ff0200'}

```

When there are more than 62, the colors are merged. Merging starts at ΔE 1.0
and loosens through ΔE 2, 3, 5, 8, 13, 21 and so on, until 62 or fewer groups
remain. The colors are taken in order of first appearance, and each joins the
first group whose color is within the tolerance. A group's color is its first
color, unaveraged, so every palette value is a real zone value.

### How long a preview takes

A preview has no size limit, so its cost grows with the zones. Each row costs
up to W² blend checks for W zones, and each merge compares a color with at
most 62 groups. A random 32x32 matrix takes well under a second, but a single
fade across 1,000 zones takes seconds. `describe` and `render` are plain
functions that block, so a caller in an event loop, such as a Home Assistant
integration, should run them in an executor:

```python
preview = await hass.async_add_executor_job(
    functools.partial(zn.describe, zones, dimensions="32x32")
)
```

### Keys

Keys are single characters from `A`-`Z`, `a`-`z` and `0`-`9`, so they never
clash with an operator and never need quoting in YAML. Each group, in order
of first appearance, takes its color's initial:

| Initial | Color |
|---|---|
| `K` | black: the largest RGB channel is under 5% of 255 |
| `W` | white: HSV saturation under 20% |
| `R` | red: hue from 345° to under 15° |
| `O` | orange: 15° to under 45° |
| `Y` | yellow: 45° to under 75° |
| `G` | green: 75° to under 165° |
| `C` | cyan: 165° to under 195° |
| `B` | blue: 195° to under 255° |
| `P` | purple: 255° to under 285° |
| `M` | magenta: 285° to under 345° |

If the uppercase initial is taken, the group takes the lowercase one. If that
is taken too, it takes the first free key in `A`-`Z`, `a`-`z`, `0`-`9` order.

### What a preview promises

When the letter colors fit in the 62 keys, merging never loosens. Parsing the
preview back onto the same dimensions then gives every zone within ΔE 1.0 of
the original: letters are exact, a run repeats its anchor exactly, and each
fade zone is within ΔE 1.0 of its blend. `None` comes back as `None`.

The bound holds before RGB rounding. An RGB palette is written as 8-bit
`"#rrggbb"`, so it can move a zone a little past ΔE 1.0, and that includes the
default palette of an `rgb` reader. An HSBK palette is never rounded, so to
keep the bound with an `rgb` reader, pass `color_mode="hsbk"`.

When merging loosens, letters and runs are within the final tolerance, and
fade zones are a best effort, because their anchors may have moved.

A preview is a picture in text, not an exact copy. To store or restore zones
exactly, use the [`colors`](notation/forms.md) form.

Errors:

- `wrong_color_count`: the number of zones isn't width × height.
- `invalid_dimensions`: the dimensions aren't valid.
- A color in the list that isn't valid raises a `ColorError`, with `field`
  set to `colors` and `column` set to its index.
- A bad `layout` or `color_mode` raises a plain `ValueError`, as do zones
  that aren't a `Zones` or a sequence (a `str`, `bytes`, a number, `None` or
  an iterator), a list without `dimensions`, and `dimensions` that don't
  match a `Zones`. These are checked before anything else.

## Image previews

`render` draws zones as LED dots, as an SVG string or as PNG bytes. It takes
the same zones and `dimensions` as `describe`, and it is also on a `Pattern`,
which draws `pattern.output(dimensions=...)`.

```python
>>> svg = zn.render(["red", None, "blue"], dimensions="3x1")
>>> svg.startswith("<svg")
True

```

Each zone is a 20 px cell holding a dot with a soft glow, on a `#111`
background. A zone left as it is (`None`) is a hatched dot. Dot colors are the
zone values as RGB. Rows are stacked in order, and the SVG has no scripts and
no external files.

### Annotating

`annotate=True` adds the text preview to the picture. Each row's `pixels` is
written under it, one character under each dot, and a legend below has one
line per key, `KEY: value`, then `? leave as is`. The characters and the keys
are exactly the `pixels` and `palette` that `describe` gives for the same
zones.

```python
>>> svg = zn.render(["red", None, "blue"], dimensions="3x1",
...                 annotate=True, color_mode="rgb")
>>> "R: [255, 0, 0]" in svg and "? leave as is" in svg
True

```

This is the picture, with `R?B` under the dots and the legend
below:

```yaml
--8<-- "docs/site/examples/annotate-keep.yaml:request"
```

![Three zones: red, one left as it is, blue, with a legend](examples/annotate-keep.svg)

The legend writes each value in `color_mode`, so it reads like the YAML you
would type: an HSBK dict (`{hue: 0, saturation: 100, brightness: 100, kelvin:
6500}`), an RGB list (`[255, 0, 0]`) or an xy dict. The default is the color
mode of the `ZoneNotation`. Named colors show `kelvin: 6500` in an HSBK
legend, because that is the default `rgb_white_kelvin`. The image grows wider
when a legend line is longer than the dots.

### Loops

With `layout="loop"` each row is a ring. The first zone is at the top and the
others run clockwise. The ring is as wide as it needs to be for neighbors to
be one cell apart, so a 120-zone loop is a big picture. With `annotate`, a
ring's caption is its whole row of `pixels`, under the ring.

![A ring of 9 zones: red, lime and blue, with a seam gap from blue back to red](examples/loop-seam.svg)

### PNG

`image="png"` returns the bytes of a PNG file. It draws the same dots without
glow or text, and hatched zones as gray stripes, at twice the size. It is
written with the standard library only. `annotate=True` with a PNG is not
supported yet and raises `ValueError`.

A PNG can be at most 16,777,216 pixels (4096 × 4096), because a loop's ring
grows with its width. A larger one raises `ValueError` before anything is
drawn; use `image="svg"`, which has no limit.

Bad `layout`, `image` and `color_mode` values raise a plain `ValueError`. A
wrong number of zones or bad dimensions raise the same errors as `describe`.
