# Input forms

Every palette value, `colors` entry, `gradient` stop and segment color can be
written in any of the forms below. The library recognizes a form by its shape
and its keys, so you never say which form you mean. The normative rules are in
[SPEC.md section 7](../spec.md).

Numbers are real numbers, not strings and not booleans. Ranges are inclusive,
and a value outside its range is an `out_of_range` error: nothing is clamped.
NaN and infinity are `out_of_range` too. Kelvin and RGB channels must be whole
numbers, so `3500.0` is fine and `3500.5` is `invalid_color`.

## Special values

```yaml
palette:
  A: turn_off      # brightness 0
  B: use_current   # leave the zone as it is, the same as ?
```

`turn_off` and `use_current` are exact and case-sensitive. A `use_current`
stop in a `gradient` is an error, because a gradient has nothing to blend it
with.

## Strings

```yaml
palette:
  A: "#f80"                  # #ff8800
  B: "#FF8000"
  C: rgb(255 128 0)          # commas are optional
  D: hsl(30, 100%, 50%)
  E: rebeccapurple
```

- **Hex** is `#rgb` or `#rrggbb`, in any case. In `#rgb` each digit is
  doubled.
- **`rgb()`** takes three whole numbers from 0 to 255.
- **`hsl()`** takes a hue in degrees (0 to 360), then a saturation and a
  lightness in percent (0 to 100, with the `%`).
- **Names** are the 148 colors of CSS Color 4, in any case, including both
  `gray` and `grey`.

`rgb()`, `hsl()` and the names are case-insensitive. A malformed function, or
a `#` string that isn't valid hex, is `invalid_color`. Any other word is
`unknown_color`.

All strings are RGB-native.

## Arrays

```yaml
palette:
  A: [255, 0, 0]           # RGB
  B: [0, 0, 0, 255]        # RGBW
  C: [0, 0, 0, 255, 255]   # RGBWW: cold white, then warm white
```

Whole numbers 0 to 255. The length picks the form: 3, 4 or 5. Any other
length is `ambiguous_color`.

## Dicts

### HSBK

```yaml
palette:
  A: {hue: 30, saturation: 100, brightness: 60, kelvin: 3500}
  B: {hue: 120}             # saturation 0, brightness 100, kelvin 3500
  C: {kelvin: 2700, brightness: 50}
```

Hue is 0 to 360 degrees, saturation and brightness are 0 to 100 percent, and
kelvin is 1000 to 10000. Use any of the four keys, at least one. A missing hue
or saturation is 0, a missing brightness is 100 and a missing kelvin is
3500. A kelvin given alone is a white (saturation 0).

HSBK dicts are HSBK-native: in the `hsbk` color mode they pass through
unchanged.

### HSV

```yaml
palette:
  A: {hue: 120, saturation: 100, value: 50}
```

All three keys. Hue 0 to 360, saturation and value 0 to 100 percent. Its
kelvin is the `rgb_white_kelvin` option, because HSV is an RGB-space model.

### RGB, RGBW and RGBWW

```yaml
palette:
  A: {red: 255, green: 128, blue: 0}
  B: {red: 0, green: 0, blue: 0, white: 255}
  C: {red: 0, green: 0, blue: 0, cold_white: 255, warm_white: 255}
```

All of the keys of the form, each a whole number 0 to 255. The white channels
add the white of their kelvin option (`white_kelvin`, `cold_white_kelvin`,
`warm_white_kelvin`) times their value to the red, green and blue channels. If
a channel then goes over 255, every channel is scaled down by the same factor,
so the color keeps its balance.

### CIE 1931 x and y

```yaml
palette:
  A: {x: 0.3, y: 0.3, brightness: 50}
```

`x` and `y` are 0 to 1, and `brightness` is 0 to 100 percent (default 100).
Brightness scales the brightest channel; it isn't luminance.

### White in mireds

```yaml
palette:
  A: {mireds: 370, brightness: 80}
```

Mireds are 100 to 1000, and the kelvin is `1 000 000 / mireds`, rounded half
to even (370 mireds is 2703 K). Saturation is 0. Write a white in kelvin with
the HSBK form above.

## Home Assistant keys

```yaml
palette:
  A: {rgb_color: [255, 0, 0], brightness: 128}
  B: {hs_color: [240, 100], color_temp_kelvin: 2700, brightness_pct: 50}
  C: {color_name: red}
  D: {color_temp_kelvin: 2700}
```

These follow Home Assistant's light service, so you can paste its values.

| Key | Value |
|---|---|
| `rgb_color`, `rgbw_color`, `rgbww_color` | 3, 4 or 5 whole numbers, 0 to 255 |
| `hs_color` | `[hue, saturation]`, 0 to 360 and 0 to 100 |
| `xy_color` | `[x, y]`, 0 to 1 |
| `color_temp_kelvin` | 1000 to 10000, whole |
| `color_name` | a CSS Color 4 name |
| `brightness` | 0 to 255 |
| `brightness_pct` | 0 to 100 |

Give one color key. The only pair that combines is `hs_color` with
`color_temp_kelvin`, which gives an HSBK color with that kelvin (3500 if there
is no `color_temp_kelvin`). `color_temp_kelvin` alone is a white: hue 0,
saturation 0. Any other pair is `ambiguous_color`, and `brightness` with
`brightness_pct` is `conflicting_brightness`.

Brightness sets the B of an HSBK color (255 is 100), and multiplies every
channel of an RGB color by `brightness / 255` or `brightness_pct / 100`. With
no brightness key, brightness is full.

## Ambiguity rules, and why

The notation refuses to guess. These all give an error instead:

- **8-digit hex** (`#ff8000c0`). CSS readers treat the last pair as alpha, and
  other readers may not. It is `invalid_color`, so nobody gets a different
  color than they expected.
- **Two-element arrays** (`[0.3, 0.6]`). They could be x and y, or hue and
  saturation. It is `ambiguous_color`: write a dict.
- **Keys from two forms** (`{hue: 1, red: 2}`) is `ambiguous_color`. A dict
  that only misses keys of one form (`{red: 1, green: 2}`) is
  `invalid_color`, and so is any unknown key.
- **A lone `brightness`** is read as HSBK, so `{brightness: 50}` is white at
  half brightness. It can't be an xy or white dict, because those need `x`
  and `y`, or `mireds`. A lone `brightness_pct` has no color, so it is
  `invalid_color`.
