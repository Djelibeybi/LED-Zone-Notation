# LED Zone Notation: library architecture

Date: 2026-11-06
Status: approved by the user 2026-11-06
Package: `led-zone-notation` on PyPI, imported as `led_zone_notation`
Repository: `Djelibeybi/LED-Zone-Notation` (the user's GitHub account, next to lifx-async)
Licence: UPL-1.0
Consumer that drives this work: `lifx.set_zones` (its design lives in a local, git-excluded `docs/superpowers/specs/2026-11-06-lifx-set-zones-design.md` in a home-assistant/core checkout), through lifx-async

Spelling: this document is in Australian English. The library itself is **US English** throughout (code, docstrings, README, `SPEC.md`, docs site), so every name below is spelt the US way (`color`, `colors`, `color_mode`).

Rename note (2026-11-06): at the user's request, `color_type` was renamed to `color_mode` everywhere, its `"cie"` value became `"xy"`, `Pattern.working` became `Pattern.color_mode`, and the concept once called the "working model" is now the reader's colour mode. `color_mode` is Home Assistant's term. This document uses the new names throughout.

## Intent

LED Zone Notation is a written notation for the colours across the zones of an LED light (a strip or a matrix), plus a Python library that reads it. People write a pattern in text that they can read at a glance; the library turns it into exact colours, in zone order, for whatever drives the LEDs.

The user's picture: it's a musical score for flashing RGB lights. The score is written once and doesn't know the instrument. The reader turns it into parts for a specific instrument: this many zones, this colour model.

Why now: the notation was designed for `lifx.set_zones`. Rather than bury the parser inside lifx-async, it's spun out so the next person who needs a pattern parser finds this one instead of writing another.

Who it's for: anyone building an LED strip or matrix controller, animation tool or interface who wants humans to describe patterns in text that is readable and unambiguously parseable. That person most likely thinks in RGB, not HSBK. The library runs on an ordinary computer under CPython and produces data that is then sent to the controller. It does not run on the microcontroller.

There are two products:

1. **The notation**, defined language-neutrally in `SPEC.md` with its own version number, so it can be implemented in C, JavaScript or anything else.
2. **The Python library**, the reference reader of that notation.

## Goals

- The same notation on the same dimensions gives the same zones, in every conforming reader.
- Readable by humans: a picture in YAML looks like the light.
- Accept as many known, structured ways of writing a colour as possible, so the library can be adopted widely.
- Neutral: the library knows nothing about any device, vendor, product or integration.
- Turn zones back into a readable text preview and an image preview, for both seeing what's on a light and teaching the notation.
- Excellent documentation from the first commit. Docs are critical for adoption.
- Meets Home Assistant's rules for requirements: published on PyPI from a public repository, OSI licence, released by CI.

## Non-goals (for now)

- Device adapters, output targets registered by other libraries, binary output, YAML output, RGBW or RGBWW output, and plugin registration of formats or colour modes. The design leaves room for each; none ships in the MVP.
- Annotated PNG images (needs a built-in pixel font; later).
- Animation, frames or timing.
- Running on a microcontroller (MicroPython or CircuitPython).
- Gradient directions other than left to right.

## Anti-goals (failure even if it works)

- Two readers, or two releases of this library, producing a different layout for the same notation and dimensions (which zone gets which colour, blend or "leave as is"), or colour values outside the conformance tolerance. See "Exactness" under Testing.
- Any knowledge of LIFX, Home Assistant or any other device or integration inside the library.
- A runtime dependency outside the standard library.
- Docs that lag the code or are written at the end.

## Constraints

- No I/O and no network. Standard library only at runtime (dev and test dependencies are fine).
- `requires-python >= 3.11`, as lifx-async.
- Fully typed, ships `py.typed`.
- **Pydantic is not used** (user asked; decided against): lifx-async has no runtime dependencies and this would become its first, and Home Assistant pins `pydantic==2.14.1` exactly, so every HA bump would risk a conflict. `parse` already validates input. Results are frozen, slotted dataclasses instead.

## Decisions

### Shape of the public API

```python
from led_zone_notation import ZoneNotation

zn = ZoneNotation(color_mode="hsbk")          # the consumer's colour mode, plus model options
pattern = zn.parse({"pixels": [...], "palette": {...}})   # or colors / gradient / segments
zones = pattern.output(dimensions="25x2", color_mode="rgb", format="python")   # -> Zones
text = pattern.output(dimensions="25x2", format="json")   # -> str (color_mode defaults to the pattern's colour mode)

preview = zn.describe(zones, dimensions="25x2")          # -> Preview(pixels, palette)
svg = zn.render(zones, dimensions="25x2", image="svg", annotate=True)   # -> str
png = zn.render(zones, dimensions="25x2", image="png")   # -> bytes
```

- **`ZoneNotation(color_mode, **model_options)`** is a configured, reusable reader. `color_mode` is the **colour mode** the consumer names: what every palette colour is converted into on parse and what blends happen in. It is read-only as `ZoneNotation.color_mode`, and each `Pattern` carries it as `Pattern.color_mode`. MVP reader colour modes: `"hsbk"` and `"rgb"`. The name follows Home Assistant's colour modes; `"hsbk"` is the LIFX-native form and isn't one of them. Model options are listed under "Colour models".
- **`parse(data)`** takes the request as a dict holding exactly one of: `pixels` with `palette`, `colors`, `gradient`, or `segments`. It takes **no dimensions**. It checks syntax, palette keys and colours, converts every colour into the reader's colour mode, and returns an immutable `Pattern`.
- **`Pattern.output(dimensions, color_mode=None, format="python")`** fits the pattern to the dimensions, converts to the output colour mode, and formats. Dimensions arrive here, so fit errors come from here. All arguments are keyword-only.
  - `dimensions`: `"WxH"` (width × height, screen order) or a `(width, height)` tuple. A strip is `"82x1"`; the Mirror's two rings are `"25x2"`; an 8×8 tile is `"8x8"`; chained tiles stacked are `"8x40"`.
  - `layout`: `"linear"` (the default) or `"loop"` (user, 2026-11-06). It says whether each row's last zone sits right next to its first (a ring, such as each Mirror ring, or a cylinder like a lantern) or far from it (a strip). It applies to every row, so `"25x2"` with `"loop"` is two rings, and a looping matrix is a cylinder. `describe` and `render` take it too. See "Loops" under the notation.
  - `color_mode` (MVP): `"hsbk"`, `"rgb"`, `"xy"` (CIE 1931 xy chromaticity plus brightness). Defaults to the pattern's colour mode.
  - `format` (MVP): `"python"` (a `Zones` dataclass, the default) or `"json"` (a string).
- **`describe(zones, dimensions, color_mode=None)`** is the reverse: zones in, a `Preview` (`pixels` plus `palette`) out. `zones` may be a `Zones` or any sequence of colours in any accepted input form (with `None` for "leave as is").
- **`render(zones, dimensions, image="svg"|"png", annotate=False, color_mode=None)`** draws the image preview. `Pattern` has convenience methods `pattern.describe(dimensions)` and `pattern.render(dimensions, ...)` that output then describe or render.
- Consumers own everything after output: device calls, wiring order (serpentine matrices, the Mirror's buffer map), filling "leave as is" zones from the device's current state.

### The notation (goes into `SPEC.md`)

Already decided before this brainstorm and adopted unchanged: `pixels` plus `palette`, the gap operators, and the `colors`, `gradient` and `segments` forms from keezppc/hass-lifx-mirror. The fitting rules below make them deterministic.

**Dimensions.** Width × height. Row `r` of `pixels` paints row `r`. Zone order for `colors` and for all output is row-major: row 0 left to right, then row 1, and so on. The number of `pixels` rows must equal the height.

**`pixels` plus `palette`.**
- `palette` maps single characters to colours. Reserved characters, never palette keys: `-`, `~`, `/`, `*`, `?`, and space.
- A letter is one zone.
- `/` gives the previous letter a fixed width: a letter followed by n slashes is n zones. `A//B//` is exactly four zones.
- `-` repeats the previous zone's content and stretches. It may follow a letter, a fixed-width letter, or `?` (so `?--` stretches "leave as is"; my call).
- `~` blends from the previous letter to the next letter and stretches. It needs a letter on both sides; `?` or a `use_current` key beside a `~` is an error.
- `*` repeats the row so far until the row is full, cutting the last repeat short. It must be the last character, and no stretch gap may appear before it.
- `?` leaves one zone as it is (output `None`).
- **Fitting a row** to width W: fixed zones are letters, fixed-width letters and `?`. Leftover L = W − fixed. Stretch gaps (`-` runs and `~` runs) share L in proportion to how many gap characters each has.
  - L < 0 is a fit error. L > 0 with no stretch gap and no `*` is a fit error. L = 0 with stretch gaps is allowed: those gaps get zero zones (my call).
  - **Rounding: largest remainder.** Each gap gets the floor of its exact share; the remaining zones go one each to the gaps with the largest fractional parts; ties go to the leftmost gap. The total is always exact.
- **Blend positions inside a `~` run:** for n blend zones between A and B, blend zone j (1-based) is at t = j / (n + 1). Neither end repeats A or B.

**`colors`.** One colour per zone, row-major, exactly W × H of them. Any accepted colour form, plus `turn_off` and `use_current`.

**`gradient`.** Two or more stops spread evenly; one stop paints every zone. Zone column i of W sits at p = i / (W − 1) (p = 0 when W = 1), so the first and last columns land exactly on the first and last stops. p falls between two neighbouring stops and is blended between them with the local t. Every row of a matrix gets the same colours: gradients run left to right.

**`segments`.** Each has `start` and `end` in percent (0 ≤ start < end ≤ 100) and a colour. Column i's position is its midpoint, (i + 0.5) / W × 100. A segment covers start ≤ position < end. Later segments win where they overlap; columns outside every segment are `turn_off`. Every row gets the same colours.

**Loops** (`layout="loop"`; the user asked for the switch, and these rules are my proposal). Only the places where the seam matters change:
- **`gradient`:** stops are spread evenly round the ring and the last stop blends back to the first, so there's no visible seam. Column i sits at p = i / W instead of i / (W − 1). `R, G, B` on a loop goes R → G → B → R.
- **`segments`:** positions are the same midpoints. A segment with start > end wraps across the seam, so `{start: 90, end: 10}` covers the last and first tenths. On a linear layout, start > end is still an error.
- **`pixels`:** a row may end with a `~` run and no letter after it. That run blends from the row's last letter round to the row's first letter. If the row also starts with `~`, the two runs join into one gap across the seam, and that gap's character count is the sum of both. A leading `-` repeats the row's last letter round the seam. On a linear layout, a row that starts with `-` or `~`, or ends with `~`, is still an error. `*` and fixed widths are unchanged.
- **`colors`:** unchanged.
- **Preview:** fade spotting doesn't look across the seam in the MVP (my call). Parsing the preview back still gives the same zones, because it writes one character per zone.
- **Image:** a looping row is drawn as a ring of LEDs, starting at the top and going clockwise. With `annotate=True`, the row's `pixels` text runs under the ring rather than round it.

**Notation version.** `SPEC.md` is "LED Zone Notation 1.0". Minor versions add (a new colour form, a new operator); a major version changes the meaning of existing notation. Until package 1.0.0 the spec is marked `1.0-draft`, then frozen as 1.0 (my call). The package exposes `led_zone_notation.NOTATION_VERSION`. Package releases move independently. **The notation data carries an optional `notation_version` field** (user, 2026-11-06, overruling my first call). It's needed because a major version changes what *existing* text means. Rejecting syntax a reader doesn't know wouldn't catch that: an old reader would silently misread a newer pattern.
- Absent means `"1.0"`. That stays true permanently, so hand-written 1.x YAML never needs it, and any 2.0 pattern must declare its version.
- A reader rejects a different major version with error code `unsupported_notation_version`, naming both versions.
- A newer minor version within the same major is accepted. Anything the reader doesn't recognise then fails as usual, and the error message notes that the pattern declares a newer minor version (my call). Minor versions only add, so a pattern that doesn't use the additions still works.
- Everything the library writes includes `notation_version`: the `Preview`, the JSON output and `to_dict()`. A round trip therefore keeps it.

**What `SPEC.md` covers:** the four forms, the gap operators, fitting and rounding, blend positions, the colour input forms with their units and defaults, the special values, blending for each model, and the conversions between models (exact formulas and constants). **What it doesn't cover (my call):** the preview algorithm. Any preview that parses back within tolerance is valid, so other readers may do previews their own way.

### Colour input forms (goes into `SPEC.md`)

Accept as many known, structured forms as possible (user). Every palette value, `colors` entry, `gradient` stop and `segments` colour may use any of them.

- **Strings**
  - Hex: `#rgb`, `#rrggbb`. **Not** `#rrggbbaa`: CSS readers would read the last pair as alpha, so 8-digit hex is rejected as ambiguous (my call). RGBW goes through a dict or list.
  - CSS named colours (the CSS Color 4 list; also what HA's `color_name` uses).
  - CSS functions: `rgb()` and `hsl()`, without alpha.
  - Special values: `turn_off` (black/brightness 0; the light stays on) and `use_current` (leave as is, the same as `?`). These names match the `lifx.set_zones` spec.
- **Dicts, recognised by their keys.** A dict whose keys belong to more than one form, or to none, is an error.
  - HSBK: `{hue, saturation, brightness, kelvin}`. Hue 0–360 degrees, saturation and brightness 0–100 percent, kelvin 1000–10000 integer. Missing parts default to hue 0, saturation 0, brightness 100, kelvin 3500 (keezppc's defaults).
  - HSV: `{hue, saturation, value}`, same units.
  - RGB / RGBW / RGBWW: `{red, green, blue}`, plus `white`, or plus `cold_white` and `warm_white`. 0–255.
  - xy: `{x, y, brightness}`, x and y 0–1, brightness 0–100 percent.
  - White: `{kelvin}` or `{mireds}`, optional `brightness` percent.
  - Home Assistant light keys: `rgb_color`, `rgbw_color`, `rgbww_color`, `hs_color`, `xy_color`, `color_temp_kelvin`, `color_name`, `brightness` (0–255), `brightness_pct`. Recognised only when at least one HA-specific key is present, so a lone `brightness` is the HSBK form (percent). `hs_color` plus `color_temp_kelvin` combine into full HSBK.
- **Bare lists, recognised by length only:** 3 = RGB, 4 = RGBW, 5 = RGBWW (HA's order: red, green, blue, cold white, warm white). `[0.3, 0.6]` could be xy or hs, so two-element lists are rejected; write a dict.
- Out-of-range values are errors, never clamped.

### Colour models

- **MVP reader colour modes:** `hsbk` and `rgb`. **MVP output colour modes:** `hsbk`, `rgb` and `xy` (CIE 1931 xy chromaticity plus brightness).
- **Blending happens in the reader's colour mode** (user agreed: the consumer names it). An HSBK palette output as HSBK is never rounded through RGB, which keeps `lifx.set_zones`' exact round trip.
  - **HSBK blend:** lifx-async's mood generator `_interpolate` is the reference. A white end (saturation 0) takes the other end's hue; hue goes the short way round; saturation and brightness are linear; kelvin is linear and rounded with round-half-even. **`turn_off` means only "brightness 0"** (user, 2026-11-06). In a blend it takes the other end's hue, saturation and kelvin, and only brightness changes, so `R~~turn_off` fades through dim red. This is the one special case beyond the reference `_interpolate`. It applies only to the `turn_off` keyword: an explicit dark colour such as `{hue: 240, saturation: 100, brightness: 0}` blends by the normal rules, which is how a user fades through a different hue. To make this work, `turn_off` stays a distinct value in the parsed pattern until blending, rather than being converted to concrete HSBK on parse. When `turn_off` isn't blended (a plain letter, a `colors` entry, or the gap outside every segment), it outputs as HSBK `{hue: 0, saturation: 0, brightness: 0, kelvin: 3500}`, RGB `[0, 0, 0]` and xy (D65 white point, brightness 0). In the `rgb` colour mode, `turn_off` is black, and the linear blend to black already keeps the colour.
  - **RGB blend:** linear per channel on the gamma-encoded 0–255 values, as WLED and FastLED do (my call).
- **Model options** on `ZoneNotation(...)`, each with a documented default:
  - `rgb_white_kelvin` (6500, sRGB's D65 white): the kelvin given to colours converted from RGB or xy into HSBK. It also defines which kelvin counts as neutral white, so RGB white → HSBK → RGB comes back as white. This is separate from the HSBK dict's own missing-kelvin default of 3500.
  - `white_kelvin` (4000): the colour temperature of a single W channel, used when converting RGBW input.
  - `cold_white_kelvin` (6500) and `warm_white_kelvin` (2700): the same, for RGBWW input.
- **Conversions** (my calls after the builder check; the exact formulas and constants go into `SPEC.md` and are pinned by conformance cases):
  - **Brightness works on gamma-encoded values, as HSV does,** not in linear light. This matches lifx-async's `HSBK.to_rgb` (`colorsys.hsv_to_rgb`), and it makes HSBK and RGB exact inverses for saturated colours.
  - HSBK to RGB: rgb = B × ((1 − S) · W(K) + S · H(h)), all on encoded values. H(h) is the fully saturated sRGB hue at full value. W(K) is the kelvin white, normalised so W(`rgb_white_kelvin`) = (1, 1, 1) and the largest channel is 1 for every other kelvin: the Planckian locus via the Kim et al. cubic approximation for xy, then xy → XYZ → linear sRGB → encoded. With S = 1 this is exactly HSV.
  - RGB to HSBK: through HSV, with kelvin = `rgb_white_kelvin`. It doesn't try to recover any other white temperature.
  - RGBW and RGBWW to RGB: the white channels are added as W(channel kelvin) × value.
  - **The Home Assistant and xy forms behave as Home Assistant does,** because that's what those users expect:
    - `xy` plus `brightness` scales the brightest channel; brightness is not luminance Y;
    - xy converts to RGB with HA's own `color_xy_to_RGB` maths (its Wide RGB D65 matrix and gamma, at full brightness, with no lamp gamut), which brings out-of-gamut channels into range itself. Corrected while planning: HA uses no gamut triangle when it has no lamp gamut, so this design doesn't either. The "never clamped" rule applies to numeric input ranges such as hue above 360, not to this;
    - `rgb_color` with `brightness` or `brightness_pct` scales the RGB values.
  - To xy: x and y come from HA's `color_RGB_to_xy_brightness` maths, unrounded, and brightness is the brightest channel in percent, so xy output reads back to the same colour within tolerance. Black outputs the D65 white point at brightness 0.
- **Round trips across models aren't promised beyond the conformance tolerance** for partly saturated colours. Within one model, round trips are exact.
- **Closeness** (used by the preview): every model converts to CIELAB through sRGB, and distance is ΔE CIEDE2000. That's one measure for all models.

### Output

- **`format="python"`** returns frozen, slotted dataclasses:
  - colour classes `HSBK(hue, saturation, brightness, kelvin)`, `RGB(red, green, blue)`, `XY(x, y, brightness)`;
  - **`Zones`** with `width`, `height`, `color_mode` and `rows`: a tuple of rows, each a tuple of colours, with `None` for "leave as is". It also has `flat()` for zone order and `to_dict()`.
- **`format="json"`** is exactly `json.dumps(zones.to_dict())`, so the two can never disagree. Its shape is `{"notation_version", "width", "height", "color_mode", "rows"}`, where each colour is a dict for `hsbk` and `xy`, a `[r, g, b]` list for `rgb`, and `null` for "leave as is".
- Units follow the input forms: HSBK in degrees, percent and integer kelvin; RGB as integers 0–255; XY as floats plus a brightness percent. HSBK floats are not rounded by the library: lifx-async quantises to device values.
- `Preview` is a dataclass with `notation_version`, `pixels` (a tuple of strings) and `palette`, plus `to_dict()`. Palette values are written in the output colour mode's own form: HSBK dicts, `#rrggbb` hex for RGB (my call, the most readable), xy dicts.

### Text preview

User: they'd want to see fades as `R~~~~B`; plain letters are acceptable when no fade can be resolved from the zones.

- **Model.** Incoming zones are first converted into the `ZoneNotation`'s colour mode, and fades are judged with that mode's blend. `color_mode` (for the palette values) defaults to the reader's colour mode.
- **Order (my call after the builder check): fades and runs first, at a fixed ΔE 1.0, on the original zone values; merging afterwards, on the letters only.**
  1. **Fades** (greedy search, controller ruling R17, 2026-11-06). On each row, scanning left to right from an anchor zone i, try ends j = i + 2, i + 3, … in turn and stop at the first `None`. An end within ΔE 1.0 of zone i isn't a fade, and the search goes on past it. Any other end is valid when every zone strictly between i and j is within ΔE 1.0 of the colour mode's blend of zones i and j at t = (k − i) / (j − i); the search stops at the first end that isn't valid, and the fade ends on the last valid end. So a fade is extended while it stays valid, rather than searched for at the farthest end, which makes it O(W²) blend checks per row of W zones instead of O(W³). If one is found, write the anchor letter, j − i − 1 `~`s and the end letter, then continue from j. This matches the `~` blend positions exactly: the preview writes one character per zone, so parsing it back at the same dimensions gives each gap exactly its own length.
  2. **Runs.** A zone within ΔE 1.0 of its run's **anchor letter** becomes `-` (corrected during implementation: comparing against the anchor, not the previous zone, stops slow drift building up, and parsing back repeats the anchor exactly). Zones that are `None` become `?`. Anything else, and every fade anchor, is a letter. A fade can't follow `-`, so a fade that starts inside a run writes its start zone as the anchor letter again (`R---R~~~B`).
  3. **Merging letter colours** (controller ruling R3, 2026-11-06). While the distinct letter colours fit in the 62 keys, only identical colours merge (tolerance 0). Only when they don't fit does the tolerance loosen, starting at ΔE 1.0 and stepping through 2, 3, 5, 8, 13, 21, … until there are 62 or fewer groups. Merging at ΔE 1.0 all the time would move run and fade anchors by up to 1.0 and break the promise below. Colours are taken in order of first appearance and each joins the first group whose colour is within the tolerance. Each group is represented by its first-seen colour, unaveraged, so the values are real device values. Groups only grow during a pass, so a pass stops as soon as it holds more than 62 groups (R17): each colour is compared with at most 62 groups, so a pass is O(62 N) for N distinct letter colours, and the result is the same as a full pass.
- **Keys.** A–Z, a–z, 0–9 (62 keys; nothing that needs YAML quoting). A key starts with the colour's initial: K for black (largest channel under 5% of 255), W for white (HSV saturation under 20%), and otherwise by hue: R [345°, 15°), O [15°, 45°), Y [45°, 75°), G [75°, 165°), C [165°, 195°), B [195°, 255°), P [255°, 285°), M [285°, 345°). If the uppercase initial is taken, try the lowercase one; otherwise use the next free key in A–Z, a–z, 0–9 order, assigned in order of first appearance.
- **Deterministic:** the same zones always give the same preview.
- **Cost** (R17). No input-size cap; the work is bounded instead: O(W²) per row for fades and runs, and O(62 N) per merge pass. A random 32x32 matrix takes well under a second, but a single 1000-zone fade takes seconds, so callers in an event loop, such as Home Assistant, should run `describe` and `render` in an executor.
- **What it promises:** if merging never had to loosen (62 or fewer distinct letter colours), parsing the preview back onto the same dimensions gives every zone within ΔE 1.0 of the original. If it did loosen, letters and runs are within the final tolerance, and fade zones are a best effort, because their anchors may have moved. The property test checks the first case. Exact restores use `colors`.

### Image preview

Chosen with mockups on 2026-11-06.

- **LED dots:** round LEDs with a soft glow on a dark background, one per zone, laid out at the dimensions. `?` zones are hatched.
- **`annotate=True`:** under each row of LEDs, that row's preview `pixels` text runs character for character in a monospaced caption, like the YAML. Below the image, a palette legend lists each key with its swatch and its value in the requested colour mode (for example `R: {hue: 0, saturation: 100, brightness: 100, kelvin: 3500}` or `R: [255, 0, 0]`), plus "? leave as is". The legend is drawn inside the SVG, so the image stands on its own.
- **Displayed colours** are converted to sRGB. Dim zones look dim; kelvin whites use W(K).
- **SVG** is plain text and supports `annotate`. **PNG** is written with `zlib` and `struct` from the standard library; in the MVP it is plain only, and `annotate=True` with `image="png"` raises an error that says annotated PNG is not supported yet.
- Images are not part of the `lifx.set_zones` response; a consumer may ask the library for one.

### Errors

- One base class, **`ZoneNotationError(ValueError)`**, with three subclasses:
  - `NotationError`: bad syntax or structure in `pixels`, `gradient`, `segments` or the request itself (for example, no form or two forms);
  - `ColorError`: a colour that is unknown, ambiguous or out of range;
  - `FitError`: a pattern that doesn't fit the dimensions.
- **Each error has attributes:**
  - `field` (`"pixels"`, `"palette"`, `"colors"`, `"gradient"`, `"segments"`, `"dimensions"`);
  - `row` and `column`, where they apply;
  - `key`, the palette key, where it applies;
  - `code`, a stable snake_case string such as `"unknown_palette_key"` or `"row_too_long"`;
  - `placeholders`, a dict of the values in the message.
- `code` and `placeholders` map one-to-one onto Home Assistant's `translation_key` and `translation_placeholders`, so HA turns any error into a translated `ServiceValidationError` without parsing messages. The English message is there for everyone else.
- The codes are part of the spec: conformance cases assert them, so other readers raise the same codes.
- **First error wins**, in a fixed order: the request structure, then the palette (in key order as given), then rows top to bottom, then columns left to right. The same bad input always gives the same error.

### Documentation first

The user's requirement: the docs stay front and centre during implementation and are not rushed out at the end.

- **`SPEC.md` and its first conformance cases are the first thing merged,** before any code. Code then implements the spec.
- **Every PR that adds or changes behaviour** updates `SPEC.md` (if the notation changes), the user docs and the conformance cases in the same PR. CI fails a PR that changes `src/` without touching `docs/` or `SPEC.md`, unless it carries the `no-docs` label.
- **A docs site from day one,** published on GitHub Pages. The generator is decided later (the user leans towards Zensical over MkDocs); what matters is the writing. It has:
  - a tutorial that teaches the notation, from one letter up to fades and `*`;
  - a page for each form and each operator;
  - the colour-forms reference;
  - the colour models and conversions;
  - preview and images;
  - errors and their codes (with a note for HA integrators on mapping them to translations);
  - the API reference.
- **The docs use the library's own images.** Every notation example shows its annotated LED preview, rendered by the library at docs build time. A change to the notation or the renderer updates the pictures, so the docs can't drift.
- **Doc code samples run as doctests** in CI.
- The README credits keezppc/hass-lifx-mirror (MIT) for `colors`, `gradient` and `segments`, and XPM for the text picture.

### Repository, build and release

- `Djelibeybi/LED-Zone-Notation`. Hatchling build, uv for development, the same lint, type-check and CI style as lifx-async.
- **Releases go through a release PR (user: python-semantic-release left alone releases far too often, and running it by hand is not wanted either; changed while planning, 2026-11-06).** release-please keeps one open PR that collects the conventional commits since the last release, with the next version and changelog. Merging to `main` builds and tests but never releases on its own; merging the release PR, when a batch is ready, tags, creates the GitHub release and publishes to PyPI through trusted publishing. The package version is dynamic (`__version__` in the package), so a release never has to touch `uv.lock`.
- Versions start at 0.1.0. 1.0.0 comes when lifx-async and the `lifx.set_zones` PR are built against it, and at that point the notation spec drops `-draft`.

### Testing

- **Exactness (my call after the builder check).** The user's requirement is that the same notation on the same dimensions always gives the same result. The parts that decide it are exact, in every reader:
  - fitting uses integer arithmetic only (largest remainder on integer shares);
  - blend and gradient positions are exact fractions (j / (n + 1), i / (W − 1)) until the final multiply;
  - the layout (which zone gets which colour, blend or "leave as is") and the error codes must match exactly.

  Colour values are floating point, and `pow` and matrix maths can differ in the last bit between languages. So the conformance cases compare colours within a fixed tolerance: hue, saturation and brightness ±0.01, kelvin ±1, RGB ±1, xy ±0.0001. The Python reference reader is bit-for-bit deterministic on its own.
- **Conformance cases** under `spec/conformance/` as language-neutral JSON. Each case gives the input (notation, dimensions, colour mode, model options, output colour mode) and either the expected zones or the expected error `code`, `field`, `row` and `column`. They cover every operator, the stretching and rounding, `colors`, `gradient` and `segments`, every colour input form, every conversion, and every error code. The Python suite runs every case, and other readers can run the same files.
- **Python-only tests** cover the API surface, the dataclasses, the JSON output, the preview (fade spotting, merging, key choice, determinism) and the images (SVG structure; a PNG that decodes).
- **Property tests** (Hypothesis, as a dev dependency) cover the round trip within one colour mode: when merging never loosened, describe, then parse the preview, then output at the same dimensions gives every zone within ΔE 1.0. A pattern of only letters and fixed widths round-trips exactly. HSBK ↔ RGB round trips are tested exact for fully saturated colours and for `rgb_white_kelvin` whites.
- Doctests for every code sample in the docs.
- Tests check behaviour from outside (input in, output out), not private helpers. This is the "Seam 1" of the `lifx.set_zones` spec.

## What this means for the `lifx.set_zones` spec

None of these are edited without the user's go-ahead. What users see doesn't change; the split between the layers moves a little.

1. **The header's "Libraries" line** says "layouts on a supplied axis". The library now takes dimensions (width × height) only, with no axis.
2. **"Where the logic lives", item 1 (the library):**
   - "against a shape given as rows and row widths" becomes width × height;
   - "laid along an axis the caller supplies" becomes left to right across every row;
   - "the caller supplies how to blend two colours and how close two colours are" becomes "the caller names its colour mode (HSBK or RGB) and the library supplies blending and CIEDE2000 closeness";
   - errors carry a `code` and `placeholders` that map to translation keys.
3. **"Where the logic lives", item 2 (lifx-async) now explicitly owns:**
   - Mirror `gradient` and `segments` along the long side: fit a `13x1` pattern with the library, then copy each colour onto the matching zones of both rings;
   - chains (fit one tile and copy it, or pass the stacked tiles as one tall matrix);
   - the Ceiling uplight as the last zone;
   - filling `None` zones from the device's state;
   - quantising HSBK to device values.
   
   The colour dict with its defaults, `turn_off` and `use_current` move from lifx-async into the library's spec, since they're now part of the notation.
4. **Colours section:** the library accepts many colour forms. Whether `lifx.set_zones` exposes all of them or documents only the HSBK dict is an open decision for that spec. Accepting them costs HA nothing extra, because the library already parses them.
5. **Preview:** the algorithm (fade spotting, CIEDE2000 merging, keys) is now defined by the library. The response shape doesn't change.
6. **Further Notes:** "Open for the user: where the library lives" is answered (`Djelibeybi/LED-Zone-Notation`). The open builder details "rounding for stretched gaps" and "the merge threshold for `preview`" are now settled by the library spec.
7. **`notation_version`:** the action schema must accept an optional `notation_version`, and the response's `state` and `preview` should carry it, so a saved state that's fed back declares the version it was written in.
8. **Loops:** lifx-async passes `layout="loop"` for the Mirror's two rings when fitting `pixels`, so `~` can blend across each ring's seam. Mirror `gradient` and `segments` keep keezppc's long-side behaviour (a linear `13x1`, copied to both rings). Strips and matrices are linear.
9. **Mirror `pixels`** are dimensions `25x2`, with row 0 front and row 1 back, so `colors` in row-major order is library zone order. This matches the spec as written.

## Left to the builder

- The exact wording of error messages, and the full list of error codes beyond the examples (each must be stable and covered by a conformance case).
- Internal module layout and private helpers.
- The exact constants for W(K) and the sRGB matrices, as long as they're written into `SPEC.md` and pinned by conformance cases.
- The SVG's exact sizes, glow and fonts, within the chosen style.
- The docs site generator (the user leans towards Zensical), navigation and theme. The docs content listed above is not left to the builder.

## Glossary candidates

Zone, Pattern, Palette, Colour mode, Dimensions, Preview, Fit. Consider a `GLOSSARY.md` in this repository once the names settle.
