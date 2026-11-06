# LED Zone Notation conformance cases

These JSON files define what a conforming reader of LED Zone Notation must
produce. They are language-neutral: any reader, in any language, can run them.
`SPEC.md` section 11 is the normative description; this page is a short guide.

## Files

| File | Covers |
|---|---|
| `pixels.json` | `pixels` operators, stretching and rounding |
| `forms.json` | `colors`, `gradient` and `segments`, and loop layouts |
| `errors.json` | error codes and where they point |
| `colors.json` | every color input form and every color error |
| `conversions.json` | conversions between HSBK, RGB and xy, for each color mode and output color mode |

More files are added as the notation grows. Every `*.json` file in this folder
is a case file.

## Format

Each file is:

```json
{"notation_version": "1.0", "cases": [ ... ]}
```

Each case has a unique `name`, a `description`, an `input` and an `expect`:

```json
{
  "name": "keep",
  "description": "?--A stretches leave-as-is across the gap",
  "input": {
    "data": {"pixels": ["?--A"], "palette": {"A": "#ff0000"}},
    "color_mode": "rgb",
    "options": {},
    "dimensions": "4x1",
    "layout": "linear",
    "output_color_mode": "rgb"
  },
  "expect": {"rows": [[null, null, null, [255, 0, 0]]]}
}
```

- `data` is the request.
- `color_mode` is the reader's color mode (`hsbk` or `rgb`), and `options` holds
  model options by name, such as `rgb_white_kelvin`. An empty object means
  the defaults.
- `dimensions` is `WxH`, `layout` is `linear` or `loop`, and
  `output_color_mode` is `hsbk`, `rgb` or `xy`.
- `expect` is one of:
  - `{"rows": [...]}`: one array per row, with each zone an HSBK object
    (`hue`, `saturation`, `brightness`, `kelvin`), an RGB array `[r, g, b]`,
    an xy object (`x`, `y`, `brightness`), or `null` for leave as is;
  - `{"error": {"code": ..., "field": ..., "row": ..., "column": ...}}`,
    where `field`, `row` and `column` may be `null`.

## Running the cases

For each case:

1. Configure a reader with the color mode `color_mode` and the `options`.
2. Parse `data`.
3. Output the pattern at `dimensions`, with `layout` and `output_color_mode`.
4. If `expect` has `rows`, compare the output zones with them, using the
   tolerances below.
5. If `expect` has `error`, the reader must raise an error at step 2 or step 3
   with exactly that `code`, `field`, `row` and `column`.

## Tolerances

Colors are compared within these tolerances, because floating-point results
can differ in the last bit between languages:

| Component | Tolerance |
|---|---|
| hue, saturation, brightness | ±0.01 |
| kelvin | ±1 |
| RGB channels | ±1 |
| x, y | ±0.0001 |

Everything else is compared exactly: the number of rows and zones, which zones
are `null`, each zone's color mode, and error codes, fields, rows and columns.

The Python reference reader runs every case as part of its test suite.
