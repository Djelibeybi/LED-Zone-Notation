# Models and conversions

A pattern can mix colors written in many forms. The library converts each one
into the reader's **color mode** when it parses the pattern, then does all
its blending in that mode. A reader's color mode is `"hsbk"` or `"rgb"`, and
output can be in any of three: `"hsbk"`, `"rgb"` or `"xy"` (CIE 1931 xy
chromaticity and brightness). The exact formulas are in
[SPEC.md section 8](../spec.md).

The name follows Home Assistant's color modes: here it is the form you ask the
library for. `"hsbk"` is the LIFX-native form and isn't one of Home
Assistant's modes.

Only the final output is rounded: HSBK stays real-valued, RGB is rounded to
integers (half to even), and xy stays real-valued.

## HSBK and RGB

Brightness works on gamma-encoded values, as HSV does, not in linear light.
That makes HSBK and RGB exact inverses for saturated colors.

HSBK to RGB, with `s = saturation / 100` and `b = brightness / 100`:

```text
rgb = 255 × b × ((1 − s) × W(kelvin) + s × H(hue))
```

`H(hue)` is the fully saturated HSV hue at full value. `W(kelvin)` is the
kelvin white described below. At full saturation this is plain HSV.

RGB to HSBK goes through HSV, and the kelvin is always the
`rgb_white_kelvin` option. It doesn't try to recover any other white
temperature, so a warm white written in HSBK doesn't come back from RGB as
warm.

## Kelvin whites

`W(K)` is the sRGB color of a white at `K` kelvin, each channel 0 to 1, with
the largest channel exactly 1. It comes from the Kim et al. (2002) cubic
approximation of the Planckian locus, converted to linear sRGB, clipped at
zero, encoded, divided channel by channel by the same result for
`rgb_white_kelvin`, then divided by its largest channel. So
`W(rgb_white_kelvin)` is exactly (1, 1, 1): that kelvin is the neutral white.

`rgb_white_kelvin` must be 1904 or more. Below that the blue channel of the
kelvin white is zero and it can't be used to normalize.

## xy output

xy conversion follows Home Assistant's `color_xy_brightness_to_RGB` and
`color_RGB_to_xy_brightness`, with their Wide RGB D65 matrices and gamma, but
without their rounding. No lamp gamut is applied.

- **xy to RGB** gives the color at full brightness. Out-of-gamut colors are
  brought into range by dividing by the largest channel.
- **RGB to xy** gives x and y, and the brightness is the brightest channel
  as a percentage, not luminance. Black gives the D65 white point
  (0.3127, 0.3290) at brightness 0.

## Round trips between color modes

Converting HSBK to RGB and back is exact for saturated colors only. These
cases lose information:

- A white with a kelvin other than `rgb_white_kelvin` returns with
  `rgb_white_kelvin`.
- xy has no kelvin, so it returns with `rgb_white_kelvin` too.
- RGB output is rounded to integers, so a round trip is within one step.
- xy brightness is the brightest channel, which reads back as the same
  color within tolerance.

## Blending

A blend runs in the reader's color mode, at an exact fraction position t. Only the
final component values become floating point.

**HSBK.** Hue goes the short way round and is always in [0, 360), so a blend
from 350 to 10 at the midpoint is 0. A white end (saturation 0) has no hue, so
it takes the other end's hue. Saturation and brightness are linear. Kelvin is
linear, then rounded half to even.

**RGB.** Each channel is linear on the encoded 0-255 values.

**`turn_off`.** The `turn_off` keyword means only "brightness 0". In HSBK, a
blend between a color X and `turn_off` keeps X's hue, saturation and kelvin and
scales its brightness:

| Blend | Result |
|---|---|
| X to `turn_off` at t | X with brightness × (1 − t) |
| `turn_off` to X at t | X with brightness × t |
| `turn_off` to `turn_off` | `turn_off` |

So `R~~turn_off` fades through dim red. In RGB, `turn_off` is (0, 0, 0).

An explicit dark color is not `turn_off`. It blends by the normal rules, so a
pattern can fade through a different hue:

```text
red to {hue: 240, saturation: 100, brightness: 0} at 1/2
  = {hue: 300, saturation: 100, brightness: 50}
```

## Model options

| Option | Default | Meaning |
|---|---|---|
| `rgb_white_kelvin` | 6500 | The kelvin given to colors converted from RGB or xy. Also the kelvin that is neutral white. At least 1904. |
| `white_kelvin` | 4000 | The color temperature of the W channel of RGBW input. |
| `cold_white_kelvin` | 6500 | The color temperature of the cold white channel of RGBWW input. |
| `warm_white_kelvin` | 2700 | The color temperature of the warm white channel of RGBWW input. |

Each is a whole number of kelvin from 1000 to 10000.
