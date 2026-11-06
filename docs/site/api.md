# API reference

The public API is `ZoneNotation`, `Pattern`, `Zones`, `Preview`,
`ColorOptions`, the three color classes and the errors. Everything is importable
from `led_zone_notation`, and every object it returns is immutable.

## Typical use

Configure a reader with a color mode, parse a request, then output the
pattern at the dimensions of your lights.

```python
>>> from led_zone_notation import ZoneNotation
>>> zn = ZoneNotation("hsbk")
>>> pattern = zn.parse({
...     "pixels": ["R~~B"],
...     "palette": {
...         "R": {"hue": 0, "saturation": 100},
...         "B": {"hue": 240, "saturation": 100},
...     },
... })
>>> zones = pattern.output(dimensions="4x1")
>>> [zone.hue for zone in zones.flat()]
[0.0, 320.0, 280.0, 240.0]
>>> pattern.output(dimensions="4x1", color_mode="rgb").flat()[0]
RGB(red=255, green=0, blue=0)

```

Ask for JSON text instead of Python objects with `format="json"`. The text is
`json.dumps(zones.to_dict())`:

```python
>>> pattern.output(dimensions="2x1", color_mode="rgb", format="json")
'{"notation_version": "1.0", "width": 2, "height": 1, "color_mode": "rgb", "rows": [[[255, 0, 0], [0, 0, 255]]]}'

```

A zone that a pattern leaves as it is comes out as `None`, and `turn_off`
comes out as black in the color mode you ask for:

```python
>>> off = ZoneNotation("rgb").parse({"colors": ["turn_off", "use_current"]})
>>> off.output(dimensions="2x1", color_mode="hsbk").flat()
(HSBK(hue=0.0, saturation=0.0, brightness=0.0, kelvin=3500), None)

```

Every problem in a request raises a `ZoneNotationError` with a stable `code`:

```python
>>> from led_zone_notation import ZoneNotationError
>>> try:
...     pattern.output(dimensions="0x1")
... except ZoneNotationError as err:
...     print(err.code, err.field)
invalid_dimensions dimensions

```

A bad `layout`, `color_mode` or `format` is a mistake in the program, so it
raises a plain `ValueError` instead.

Turn zones back into a readable `pixels` and `palette` with `describe`. See
[Previews](previews.md):

```python
>>> pattern.describe(dimensions="4x1", color_mode="rgb").to_dict()
{'notation_version': '1.0', 'pixels': ['R~~B'], 'palette': {'R': '#ff0000', 'B': '#0000ff'}}

```

Draw zones as an SVG or PNG with `render`. See
[Image previews](previews.md#image-previews). A PNG can be at most 16,777,216
pixels (4096 × 4096); a larger one raises `ValueError`, so draw it as an SVG.

## ZoneNotation

::: led_zone_notation.ZoneNotation
    options:
      heading_level: 3

## ColorOptions

`ZoneNotation.options` and `Pattern.options` are a `ColorOptions`. You don't
need to make one: pass the options to `ZoneNotation` by name, and it checks
them.

```python
>>> from led_zone_notation import ColorOptions
>>> ZoneNotation(white_kelvin=3000).options == ColorOptions(white_kelvin=3000)
True

```

::: led_zone_notation.ColorOptions
    options:
      heading_level: 3

## Pattern

::: led_zone_notation.Pattern
    options:
      heading_level: 3
      # Its constructor is private: make a pattern with ZoneNotation.parse.
      show_signature: false

## Zones

::: led_zone_notation.Zones
    options:
      heading_level: 3

## Preview

::: led_zone_notation.Preview
    options:
      heading_level: 3

## Color classes

::: led_zone_notation.HSBK
    options:
      heading_level: 3

::: led_zone_notation.RGB
    options:
      heading_level: 3

::: led_zone_notation.XY
    options:
      heading_level: 3

## Errors

See [Errors](errors.md) for the codes.

::: led_zone_notation.ZoneNotationError
    options:
      heading_level: 3

::: led_zone_notation.NotationError
    options:
      heading_level: 3

::: led_zone_notation.ColorError
    options:
      heading_level: 3

::: led_zone_notation.FitError
    options:
      heading_level: 3
