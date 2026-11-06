# LED Zone Notation 1.0-draft

LED Zone Notation is a written notation for the colors across the zones of an
LED light, such as a strip, a ring or a matrix. A person writes a pattern as
text they can read at a glance. A reader turns that pattern into exact colors,
in zone order, for a given number of zones and a given color model.

This document defines the notation independently of any programming language,
so it can be implemented in any language. The Python package
`led-zone-notation` is the reference reader.

This is a draft. It is marked `1.0-draft` until the reference package reaches
version 1.0.0. It is then frozen as LED Zone Notation 1.0.

The key words "MUST", "MUST NOT", "SHOULD" and "MAY" are to be read as
described in RFC 2119.

## Contents

1. [Terms](#1-terms)
2. [Requests](#2-requests)
3. [`pixels`](#3-pixels)
4. [Fitting a row](#4-fitting-a-row)
5. [Loops](#5-loops)
6. [`colors`, `gradient` and `segments`](#6-colors-gradient-and-segments)
7. [Color input forms](#7-color-input-forms)
8. [Color models, blending and conversions](#8-color-models-blending-and-conversions)
9. [Versioning](#9-versioning)
10. [Errors](#10-errors)
11. [Conformance](#11-conformance)

## 1. Terms

Zone
: One independently colored LED, or group of LEDs, on a light.

Dimensions
: The size of the light as width × height, written `WxH` in screen order.
  A strip of 82 zones is `82x1`. Two rings of 25 zones each are `25x2`. An
  8 × 8 matrix is `8x8`. Both parts are whole numbers of at least 1, written
  in ASCII digits with no sign and no spaces. The separator is `x`, `X` or
  `×` (U+00D7). Anything else is `invalid_dimensions`. A reader MAY also
  accept dimensions as a pair of integers in its own API. A reader MAY treat
  a width or height too large to be the length of one of its arrays as
  `invalid_dimensions`. A reader that does this SHOULD use its platform's
  largest array length (for example, Python's `sys.maxsize`) as the limit,
  so `invalid_dimensions` is what it reports for dimensions it cannot
  represent.

Row
: One horizontal line of zones, `W` zones long. Row 0 is the top row.
  Columns are numbered from 0, left to right.

Zone order
: Row-major: row 0 from left to right, then row 1, and so on. Every output
  and the `colors` form use zone order.

Layout
: Either `linear` or `loop`. It applies to every row. In a `linear` row, the
  last zone is far from the first, as on a strip. In a `loop` row, the last
  zone sits next to the first, as on a ring or round a cylinder. The default
  is `linear`.

Color mode
: The form a reader is configured with: `hsbk` or `rgb`. Every color in a
  pattern is converted into the reader's color mode when the pattern is
  read, and every blend is computed in it. The name follows Home Assistant's
  color modes; `hsbk` is the LIFX-native form and is not one of them.

Output color mode
: The color mode the zones are written in: `hsbk`, `rgb` or `xy` (CIE 1931
  xy chromaticity and brightness). It defaults to the reader's color mode.

Leave as is
: A zone the pattern does not change. Its output is `null`.

Pattern
: A request that has been read and checked, and does not yet know its
  dimensions. Fitting a pattern to dimensions gives the zones.

Reading a pattern has two stages. **Parsing** takes the request and the
color mode and checks everything that does not depend on the dimensions
or the layout. **Output** takes the dimensions, the layout and the output
color mode, fits the pattern and converts the colors. Each error in
[section 10](#10-errors) says which stage raises it.

## 2. Requests

A request is a mapping (a JSON object) with these top-level fields:

| Field | Value |
|---|---|
| `pixels` | An array of strings, one per row. See [section 3](#3-pixels). |
| `palette` | An object that maps single-character keys to colors. Used with `pixels`. |
| `colors` | An array of colors, one per zone in zone order. |
| `gradient` | An array of one or more colors, spread evenly across each row. |
| `segments` | An array of segments, each a span of each row in percent with a color. |
| `notation_version` | Optional. A string such as `"1.0"`. See [section 9](#9-versioning). |

A request holds exactly one **form**:

- `pixels` together with `palette`;
- `colors`;
- `gradient`;
- `segments`.

The checks on the request structure are made in this order:

1. A request that isn't a mapping is `invalid_request`.
2. `notation_version`, when present, MUST be a string of the form
   `<major>.<minor>`, each part one to nine ASCII digits. Anything else is
   `invalid_notation_version`. A different major version is
   `unsupported_notation_version`.
3. Any top-level field not in the table above is `unknown_field`. The first
   unknown field in the request's own key order is reported.
4. The forms are counted, with `pixels` and `palette` counting together as
   one form. No form is `no_form`. More than one form is `multiple_forms`.
   `pixels` without `palette` is `pixels_without_palette`, and `palette`
   without `pixels` is `palette_without_pixels`.
5. A form field whose value has the wrong type is `invalid_request`, with
   `field` naming it: `pixels` MUST be an array of strings, `palette` an
   object, and `colors`, `gradient` and `segments` arrays.

## 3. `pixels`

`pixels` draws the light as text, one string per row. Row `r` of `pixels`
paints row `r` of the light. Each string is read one Unicode code point at a
time, and a column number in an error counts code points from 0.

### 3.1 The palette

`palette` maps keys to colors. Each key MUST be exactly one Unicode code
point, and MUST NOT be one of the reserved characters `-`, `~`, `/`, `*`, `?`
or space (U+0020). A key that breaks either rule is `invalid_palette_key`. A
character that is a key on screen but more than one code point, such as an
emoji followed by a variation selector, is therefore not a valid key.

Each palette value is any color from [section 7](#7-color-input-forms),
including the special values `turn_off` and `use_current`. A key whose value
is `use_current` is a **keep key**: it behaves exactly like `?`.

The palette is checked in its own key order. For each entry the key is checked
first, then the value.

### 3.2 Characters

| Character | Name | Meaning |
|---|---|---|
| a palette key | letter | One zone of that key's color. |
| `/` | fixed width | Gives the letter before it a fixed width. A letter followed by n slashes is n zones. |
| `-` | repeat | Repeats the previous zone's content and stretches. |
| `~` | blend | Blends from the previous letter to the next letter and stretches. |
| `*` | repeat row | Repeats the row so far until the row is full. |
| `?` | keep | One zone left as is. |

Any other character is `unknown_palette_key`, with `key` set to that
character.

A **run** is a maximal sequence of the same operator character. A run of `-`
or `~` is a **gap**. The **count** of a gap is its number of characters.

### 3.3 Rules

A row is checked from left to right, and each check is made when its
character is read. The first check that fails is the error.

- An empty row is `empty_row`.
- A character that is neither a palette key nor one of `/ - ~ * ?` is
  `unknown_palette_key`, at its column.
- `/` MUST follow a letter, or a `/` that itself follows a letter. Otherwise
  it is `slash_needs_letter`, at the `/`. A `/` after `?` or a keep key is an
  error.
- `-` MUST follow a letter, a fixed-width letter, `?`, a keep key or another
  `-`. A `-` that follows `~` is `dash_needs_zone`, at the `-`. When that
  `~` run starts the row, it is a seam gap, so this check is made at output
  instead ([section 5.1](#51-pixels)). The rest of the row is still checked
  at parse time, so a later error in it comes first, on either layout:
  `~-~R` is `blend_needs_letters` at column 2, `~-/R` is
  `slash_needs_letter` at column 2 and `~-*` is `stretch_before_star` at
  column 2. A `-` at column 0 is a seam gap (see [section 5](#5-loops)),
  checked at output.
- `~` needs a letter on both sides. The character before a `~` run MUST be a
  letter or the last `/` of a fixed-width letter, and the character after it
  MUST be a letter. A `?` or a keep key on either side is `blend_beside_keep`,
  at the `~` that touches it. A `-` before a `~` is `blend_needs_letters`, at
  the `~`. A `-`, `/` or `*` after a `~` run fails by that character's own
  rule. A `~` run at the start or the end of a row is a seam gap, checked at
  output. A palette key whose value is `turn_off` is a letter, and MAY sit
  beside `~`.
- `*` MUST be the last character of the row (`star_not_last`, at the `*`).
  No gap may appear before it (`stretch_before_star`, at the `*`). It needs at
  least one zone before it (`nothing_to_repeat`, at the `*`). These are
  checked in that order.

### 3.4 Zones

The **fixed zones** of a row are its plain letters (1 zone each), its
fixed-width letters (n zones for n slashes) and each `?` or keep key (1 zone
each). Each gap is filled at output by [section 4](#4-fitting-a-row):

- a `-` gap of n zones repeats the previous zone's content n times: the
  letter's color after a letter or fixed-width letter, and leave as is after
  `?` or a keep key;
- a `~` gap of n zones between letters X and Y blends from X to Y, as in
  [section 4.3](#43-blend-positions).

## 4. Fitting a row

Fitting gives every row exactly `W` zones. It uses exact arithmetic only,
integers and fractions with no floating point, so every reader gets the same
layout.

At output, the number of `pixels` rows MUST equal the height `H`, or it is
`row_count_mismatch`. Rows are then fitted from top to bottom. For each row,
in this order:

1. The seam rules in [section 5](#5-loops) apply. On a `linear` layout, a row
   that starts with `-` or `~`, or ends with `~`, is `seam_gap_on_linear`,
   at the first character of the offending run. If a row has such a run at
   both ends, the leading run is the one reported, at column 0.
2. Let F be the number of fixed zones and L = W − F the **leftover**.
3. If the row ends with `*`, the zones before the `*` form a sequence S of F
   zones. If F > W, it is `row_too_long`. Otherwise S is repeated from the
   start of the row until the row has W zones, and the last repeat is cut
   short.
4. Otherwise, if L < 0, it is `row_too_long`. If L > 0 and the row has no gap,
   it is `row_too_short`.
5. Otherwise the gaps share L by largest remainder
   ([section 4.1](#41-largest-remainder)), with each gap's count as its weight.
   If L = 0, every gap gets zero zones. This is not an error.

### 4.1 Largest remainder

`largest_remainder(T, w)` shares a whole number T between k gaps with
integer weights w₁ … wₖ, listed in row order. Every weight is at least 0
and their sum is at least 1. (A gap's weight is its count, so it is at least
1; a weight of 0 occurs only in the seam split of [section 5.1](#51-pixels).)

```text
S         = w1 + ... + wk
share_i   = T × w_i
floor_i   = share_i div S          (integer division)
rem_i     = share_i mod S
extra     = T − (floor_1 + ... + floor_k)
order the gaps by rem_i, largest first; ties go to the leftmost gap
gap i gets floor_i, plus 1 if it is among the first `extra` gaps in that order
```

The sizes always add up to exactly T.

Worked example: `A--B----C` on width 16 has F = 3 and L = 13. The weights are
2 and 4, so S = 6. The shares are 26 and 52, the floors 4 and 8, and the
remainders 2 and 4. One zone is left over, and it goes to the second gap. The
gaps get 4 and 9 zones, and the row is A × 5, B × 10, C × 1.

Tie example: `A-B-C` on width 4 has L = 1 and two gaps of weight 1. Both
remainders are 1, so the leftmost gap gets the zone: A, A, B, C.

### 4.2 Gap order

Gaps are listed in row order, by the column of their first character. A seam
gap on a loop ([section 5](#5-loops)) is listed by its leading part when it
has one (so it is first), and otherwise by its trailing part.

### 4.3 Blend positions

A `~` gap of n zones between letters X and Y gives, for j = 1 … n, the blend
of X and Y at

```text
t = j / (n + 1)
```

Neither end repeats X or Y: X and Y are their own zones, either side of the
gap. t is an exact fraction until the blend itself is computed
([section 8.3](#83-blending)).

## 5. Loops

On a `loop` layout, the end of each row joins its start. Only the rules where
that seam matters change.

### 5.1 `pixels`

A row MAY end with a `~` run, with no letter after it, and MAY start with a
`~` run, with no letter before it. Either run blends round the seam from the
row's last letter X to its first letter Y. Together they form one **seam
gap**:

1. Let a be the count of the trailing `~` run and b the count of the leading
   `~` run. Either MAY be 0 (a row with only one of the runs), but not both.
2. The seam gap is one gap of weight a + b. It shares the leftover with every
   other gap of the row by largest remainder
   ([section 4.1](#41-largest-remainder)), in the order of
   [section 4.2](#42-gap-order), and gets n zones.
3. The n zones are split between the two parts with
   `largest_remainder(n, [a, b])`. The trailing part gets n_t zones and the
   leading part gets n − n_t. A tie goes to the trailing part, because it is
   listed first.
4. For j = 1 … n, zone j of the seam gap is the blend of X and Y at
   t = j / (n + 1) ([section 8.3](#83-blending)). Zones j = 1 … n_t end the
   row, in order. Zones j = n_t + 1 … n start the row, in order.

A row MAY also start with a `-` run. It is its own gap, listed first, and it
repeats the row's last letter. A `?` or keep key after the last letter is
skipped: `-R?` repeats R, not leave as is.

On a `linear` layout, a row that starts with `-` or `~`, or ends with `~`, is
`seam_gap_on_linear` ([section 4](#4-fitting-a-row)), and none of the checks
below are made. On a `loop`, the row is read as if its end joins its start.
These checks apply only to a row that passed every parse-time check of
[section 3.3](#33-rules). So `~?` stays `blend_beside_keep` at column 0, from
parse time, even though it has no letter. The checks are made at output, for
each row, in this order:

1. A row that contains `~` but no letter at all, such as `~~` or `~-`, is
   `blend_needs_letters`, at column 0.
2. In a row that starts with `~`, the character before that run, across the
   seam, is the row's last character. It MUST be a letter, the last `/` of a
   fixed-width letter, or the end of a trailing `~` run. A `?` or a keep key
   there is `blend_beside_keep`, and a `-` there is `blend_needs_letters`,
   both at column 0. A `-` straight after the leading run is
   `dash_needs_zone`, at that `-`. (A `?` or a keep key straight after it is
   `blend_beside_keep` at parse time, by [section 3.3](#33-rules).)
3. In a row that starts with `-`: if the row ends with `~`, the `-` follows
   that `~` across the seam, and it is `dash_needs_zone`, at column 0.
   Otherwise, if the row has no letter, it is `nothing_to_repeat`, at
   column 0.
4. In a row that ends with `~` and starts with neither `~` nor `-`, the first
   character MUST be a letter. A `?` or a keep key there is
   `blend_beside_keep`, at the row's last `~`, which touches it across the
   seam.

The character before a trailing `~` run is checked at parse time, by
[section 3.3](#33-rules). These errors are `NotationError`s. `*` and fixed
widths are unchanged on a loop.

Example: `~R~~G~~B~` on a `9x1` loop has F = 3, L = 6 and three gaps, each of
weight 2: R to G, G to B, and the seam gap B to R (a = 1, b = 1). Each gets
2 zones. The seam gap's 2 zones split 1 and 1: the last zone of the row is the
blend of B and R at 1/3, and the first zone is the blend at 2/3.

Example: `-R--B` on a `5x1` loop has F = 2, L = 3 and two gaps: the leading
`-` (weight 1), which repeats B, and the `--` after R (weight 2). They get 1
and 2 zones, so the row is B, R, R, R, B.

### 5.2 `gradient`

On a loop, the stops are spread evenly round the ring, and the last stop
blends back to the first. See [section 6.2](#62-gradient).

### 5.3 `segments`

On a loop, a segment with `start` > `end` wraps across the seam. See
[section 6.3](#63-segments).

### 5.4 `colors`

`colors` is the same on both layouts.

## 6. `colors`, `gradient` and `segments`

### 6.1 `colors`

`colors` gives one color per zone in zone order, exactly W × H of them, or it
is `wrong_color_count` at output. Each entry is any color from
[section 7](#7-color-input-forms), including `turn_off` and `use_current`
(which gives leave as is).

### 6.2 `gradient`

`gradient` is an array of S ≥ 1 stops. An empty array is `empty_gradient`. A
stop MAY be `turn_off`. A stop that is `use_current` is `keep_in_gradient`,
with `column` set to the stop's index. Every row gets the same colors: a
gradient runs from left to right.

One stop paints every zone with that stop.

With S ≥ 2 stops, column i of W sits at position p, and stop k sits at
position q_k:

| Layout | p | q_k |
|---|---|---|
| `linear` | i / (W − 1), or 0 when W = 1 | k / (S − 1) |
| `loop` | i / W | k / S |

A width-1 linear gradient therefore takes the first stop.

If p equals some q_k, the zone is stop k itself. Otherwise p lies strictly
between two neighboring stops, k and k + 1, and the zone is the blend of
stop k and stop k + 1 at the local position

```text
t = (p − q_k) / (q_(k+1) − q_k)
```

On a loop, the interval after the last stop runs from stop S − 1 back to stop
0, with q_S = 1. So `R, G, B` on a loop goes R → G → B → R. p, q and t are
exact fractions.

### 6.3 `segments`

`segments` is an array of segments. Each segment is an object with numeric
`start` and `end` in percent, and a color in one of two shapes:

- `{"start": 0, "end": 50, "color": <color>}`, where `<color>` is any color
  from [section 7](#7-color-input-forms); or
- `{"start": 0, "end": 50, <color dict keys>}`, where the object's keys other
  than `start` and `end` are read together as one color dict, as in
  `{"start": 0, "end": 50, "hue": 120, "saturation": 100}`.

At parse time, a segment that isn't an object, that has `color` together with
any key other than `start` and `end`, that has neither `color` nor any color
keys, or whose `start` or `end` is missing, is not a number (booleans are not
numbers), is NaN or infinite, is below 0 or above 100, or whose `start` equals
its `end`, is `invalid_segment`, with `column` set to the segment's index.
`start` > `end` is accepted at parse time.

At output, column i of W is represented by its midpoint

```text
m_i = (2i + 1) / (2W) × 100
```

A segment with `start` < `end` covers the columns with `start` ≤ m_i < `end`.
On a loop, a segment with `start` > `end` wraps across the seam, and covers
the columns with m_i ≥ `start` or m_i < `end`. So `{start: 90, end: 10}`
covers the last and first tenths. On a linear layout, a segment with
`start` > `end` is `invalid_segment` at output, with `column` set to the first
such segment's index.

Comparisons are exact. A bound given as a binary floating-point number is
compared as its exact value.

Later segments win where they overlap. Columns outside every segment are
`turn_off`. A segment whose color is `use_current` leaves its columns as is.
Every row gets the same colors.

## 7. Color input forms

Every palette value, `colors` entry, `gradient` stop and segment color MAY use
any of these forms. Each form is **HSBK-native** or **RGB-native**, which
decides how it is converted into the reader's color mode
([section 8.4](#84-input-conversion)).

Out-of-range values are errors (`out_of_range`) and are never clamped. A
number is a JSON number: a string, a boolean or `null` where a number is
expected is `invalid_color`, naming the component. NaN and infinity are
`out_of_range`. Ranges are inclusive. A component is checked for its range
first, then for being a whole number where one is required, so kelvin `999.5`
is `out_of_range` and kelvin `3500.5` is `invalid_color`.

### 7.1 Strings

- **Special values.** `turn_off` (brightness 0; see
  [section 8.3](#83-blending)) and `use_current` (leave as is, the same as
  `?`). They are exact and case-sensitive.
- **Hex.** `#rgb` or `#rrggbb`, case-insensitive. In `#rgb` each digit is
  doubled, so `#f80` is `#ff8800`. A string starting with `#` that isn't
  exactly 3 or 6 hex digits is `invalid_color`, and
  `#rrggbbaa` in particular is rejected as ambiguous: CSS readers would read
  the last pair as alpha. RGB-native.
- **`rgb()`.** `rgb(r g b)` or `rgb(r, g, b)`, with whole numbers 0–255 (so
  `255.0` is accepted, and `-1` or `256` is `out_of_range`). No alpha and no
  percentages. RGB-native.
- **`hsl()`.** `hsl(h s% l%)` or `hsl(h, s%, l%)`, with hue in degrees 0–360
  and saturation and lightness in percent 0–100, each of which MAY have a
  decimal part. The percent signs are required. No alpha. Converted to RGB by
  the CSS Color 4 HSL algorithm, without rounding. RGB-native.
- **Named colors.** The 148 named colors of CSS Color 4 (for example `red`,
  `rebeccapurple`, and both `gray` and `grey`), case-insensitive. RGB-native.
- Function names are case-insensitive, and whitespace inside the parentheses
  is optional around commas. A malformed function is `invalid_color`.
- A function name is followed directly by `(`, and the string ends with its
  `)`. So `rgb (1 2 3)`, with a space before the parenthesis, is not a
  function and is `unknown_color`, and `rgb(1 2 3) `, with whitespace after
  the `)`, is not closed and is `invalid_color`.
- A number inside `rgb()` or `hsl()` is an optional `+` or `-`, then ASCII
  digits `0`–`9` with at most one decimal point, which may come first or last
  (`5`, `5.`, `5.25`, `.25`). Nothing else is a number: no exponent, no
  underscores and no other Unicode digits, so `hsl(٣ 100% 50%)` is
  `invalid_color`. Whitespace inside the parentheses is ASCII space, tab, line
  feed, carriage return or form feed, so a no-break space (U+00A0) between
  numbers is `invalid_color`.
- Case-insensitive means ASCII case only: `A`–`Z` match `a`–`z`, and no
  other character folds. So `blacK` is `black`, but `blac` followed by the
  kelvin sign (U+212A) is `unknown_color`.
- Any other string is `unknown_color`.

### 7.2 Dicts

A dict is recognized by its keys. Each form has **allowed** keys and
**required** keys:

| Form | Allowed keys | Required keys | Units and defaults | Native |
|---|---|---|---|---|
| HSBK | `hue`, `saturation`, `brightness`, `kelvin` | at least one | hue 0–360 degrees, saturation and brightness 0–100 percent, kelvin 1000–10000 whole. Missing parts default to hue 0, saturation 0, brightness 100, kelvin 3500. | HSBK |
| HSV | `hue`, `saturation`, `value` | all three | hue 0–360, saturation and value 0–100. Kelvin is `rgb_white_kelvin`. | HSBK |
| RGB | `red`, `green`, `blue` | all three | 0–255 each | RGB |
| RGBW | `red`, `green`, `blue`, `white` | all four | 0–255 each | RGB |
| RGBWW | `red`, `green`, `blue`, `cold_white`, `warm_white` | all five | 0–255 each | RGB |
| xy | `x`, `y`, `brightness` | `x`, `y` | x and y 0–1, brightness 0–100 percent, default 100 | RGB |
| White | `mireds`, `brightness` | `mireds` | mireds 100–1000, brightness 0–100 percent, default 100 | HSBK |
| Home Assistant | `rgb_color`, `rgbw_color`, `rgbww_color`, `hs_color`, `xy_color`, `color_temp_kelvin`, `color_name`, `brightness`, `brightness_pct` | at least one color key | see [section 7.3](#73-home-assistant-keys) | see 7.3 |

A white given in kelvin, `{kelvin}` or `{kelvin, brightness}`, is an HSBK dict
with saturation 0. A white in mireds has kelvin = round(1 000 000 / mireds),
rounded half to even, and saturation 0.

A dict is matched in this order:

1. A dict with no keys, or any key that no form allows, is `invalid_color`.
2. If exactly one form allows every key and has all its required keys, the
   dict is that form.
3. If some form allows every key but required keys are missing, it is
   `invalid_color`.
4. Otherwise the keys come from more than one form, and it is
   `ambiguous_color`.

So a lone `brightness` is an HSBK dict, and `{hue, red}` is ambiguous.

The values of a dict are checked in the order its form's keys are listed in
the table, not in the dict's own key order, and the first bad value is the
error. So `{saturation: "x", hue: 400}` is `out_of_range` for `hue`.

Kelvin MUST be a whole number: `3500.0` is accepted as 3500, and `3500.5` is
`invalid_color`. RGB-family channels (in dicts, arrays, `rgb()` and the Home
Assistant keys) MUST be whole numbers in the same way.

### 7.3 Home Assistant keys

These keys follow Home Assistant's light service, so its users can paste
values directly.

| Key | Value | Native |
|---|---|---|
| `rgb_color` | `[r, g, b]`, 0–255 | RGB |
| `rgbw_color` | `[r, g, b, w]`, 0–255 | RGB |
| `rgbww_color` | `[r, g, b, cw, ww]`, 0–255 | RGB |
| `hs_color` | `[hue, saturation]`, 0–360 and 0–100 | HSBK |
| `xy_color` | `[x, y]`, 0–1 | RGB |
| `color_temp_kelvin` | 1000–10000 whole | HSBK |
| `color_name` | a CSS Color 4 name | RGB |
| `brightness` | 0–255 | — |
| `brightness_pct` | 0–100 | — |

- A dict MUST have exactly one color key, except that `hs_color` and
  `color_temp_kelvin` together combine into one HSBK color. Any other pair of
  color keys is `ambiguous_color`.
- `brightness` and `brightness_pct` together are `conflicting_brightness`.
- A dict is checked in this order: its key set (`ambiguous_color`), then
  `conflicting_brightness`, then the values, in the order the keys are listed
  in the table above.
- `hs_color` gives HSBK(hue, saturation, B, K), where K is
  `color_temp_kelvin` or 3500. `color_temp_kelvin` alone gives
  HSBK(0, 0, B, K).
- A Home Assistant value of the wrong shape (for example an `rgb_color` that
  isn't an array of three numbers) is `invalid_color`, and an unknown
  `color_name` is `unknown_color`.
- For HSBK-native colors, B is `brightness` / 255 × 100, or `brightness_pct`,
  or 100 when neither is given. For RGB-native colors, every channel is
  multiplied by `brightness` / 255 or by `brightness_pct` / 100.

### 7.4 Arrays

A bare array is recognized by its length only: 3 is RGB, 4 is RGBW and 5 is
RGBWW (Home Assistant's order: red, green, blue, cold white, warm white),
with whole numbers 0–255. Any other length is `ambiguous_color`. In particular
a two-element array could be xy or hs, so it is rejected: write a dict.

### 7.5 Anything else

A color that is not a string, a dict or an array (a number, a boolean,
`null`) is `invalid_color`.

## 8. Color models, blending and conversions

### 8.1 Models

| Model | Components | Units |
|---|---|---|
| HSBK | hue, saturation, brightness, kelvin | hue degrees 0–360, saturation and brightness percent 0–100, kelvin whole 1000–10000 |
| RGB | red, green, blue | 0–255. In the `rgb` color mode these are real numbers; in output they are integers. |
| xy | x, y, brightness | CIE 1931 x and y chromaticity, brightness percent 0–100 |

A reader's color mode is `hsbk` or `rgb`. The output color modes are `hsbk`,
`rgb` and `xy`. HSBK output is not rounded. RGB output is rounded to integers,
half to even, only at output.

### 8.2 Model options

A reader takes these options, each with a default:

| Option | Default | Meaning |
|---|---|---|
| `rgb_white_kelvin` | 6500 | The kelvin given to colors converted from RGB or xy into HSBK. It also defines which kelvin is neutral white: W(`rgb_white_kelvin`) = (1, 1, 1). This is separate from the HSBK dict's own missing-kelvin default of 3500. |
| `white_kelvin` | 4000 | The color temperature of the W channel of RGBW input. |
| `cold_white_kelvin` | 6500 | The color temperature of the cold white channel of RGBWW input. |
| `warm_white_kelvin` | 2700 | The color temperature of the warm white channel of RGBWW input. |

Each option is a whole number of kelvin from 1000 to 10000. In addition,
E(`rgb_white_kelvin`) in [section 8.5](#85-kelvin-white) MUST have no zero
channel, or W cannot be normalized; with the constants below, that means
`rgb_white_kelvin` is 1904 or more. A bad option is a configuration mistake
of the program using the reader, not an error in a pattern, so it has no
error code.

### 8.3 Blending

Blends are computed in the reader's color mode, at the exact position t from
[section 4.3](#43-blend-positions) or [section 6.2](#62-gradient). A reader
SHOULD compute with t as an exact fraction and convert to floating point only
for the final component values. Blended kelvin is rounded from the exact
value.

**HSBK.** For a blend from start A to end B at t:

```text
start_hue = B.hue if A.saturation == 0 else A.hue
end_hue   = A.hue if B.saturation == 0 else B.hue
delta     = ((end_hue − start_hue + 180) mod 360) − 180
hue        = (start_hue + delta × t) mod 360
saturation = A.saturation + (B.saturation − A.saturation) × t
brightness = A.brightness + (B.brightness − A.brightness) × t
kelvin     = round_half_even(A.kelvin + (B.kelvin − A.kelvin) × t)
```

A white end (saturation 0) takes the other end's hue, and hue goes the short
way round. `mod` gives a result with the sign of the divisor, in [0, 360).

**`turn_off` in HSBK.** `turn_off` means only "brightness 0". In a blend with
an HSBK color X:

```text
X to turn_off at t:   HSBK(X.hue, X.saturation, X.brightness × (1 − t), X.kelvin)
turn_off to X at t:   HSBK(X.hue, X.saturation, X.brightness × t, X.kelvin)
turn_off to turn_off: turn_off
```

So `R~~turn_off` fades through dim red. This applies only to the `turn_off`
keyword: an explicit dark color such as
`{hue: 240, saturation: 100, brightness: 0}` blends by the normal rules, which
is how a pattern fades through a different hue. A reader MUST keep `turn_off`
distinct from concrete colors until blending.

**RGB.** Linear per channel on the encoded 0–255 values:

```text
c = A.c + (B.c − A.c) × t      for c in red, green, blue
```

In the `rgb` color mode, `turn_off` is (0, 0, 0).

**Unblended `turn_off`.** A `turn_off` that is not blended (a letter, a
`colors` entry, a gradient of one stop, or a column outside every segment) is
output as HSBK `{hue: 0, saturation: 0, brightness: 0, kelvin: 3500}`, RGB
`[0, 0, 0]`, or xy `{x: 0.3127, y: 0.3290, brightness: 0}`.

### 8.4 Input conversion

Each input color is converted into the reader's color mode when the pattern
is parsed:

| Native | Color mode `hsbk` | Color mode `rgb` |
|---|---|---|
| HSBK | unchanged | HSBK to RGB ([8.6](#86-hsbk-and-rgb)) |
| RGB | RGB to HSBK ([8.6](#86-hsbk-and-rgb)) | unchanged |

RGB-native forms give real-valued RGB on 0–255:

- **RGBW and RGBWW.** Each white channel adds W(k) × value to the RGB
  channels, where k is the channel's kelvin option and W is the kelvin white
  of [section 8.5](#85-kelvin-white). If any channel then exceeds 255, every
  channel is multiplied by 255 / (the largest channel).
- **xy and `xy_color`.** The RGB of x and y at full brightness
  ([section 8.7](#87-xy)), with every channel then scaled by the brightness:
  brightness / 100 for the xy dict, and as in
  [section 7.3](#73-home-assistant-keys) for `xy_color`. Brightness scales the
  brightest channel; it is not luminance Y.

### 8.5 Kelvin white

W(K) is the encoded sRGB color of a white of K kelvin, with each channel 0–1,
normalized so that W(`rgb_white_kelvin`) = (1, 1, 1) exactly and the largest
channel is 1 for every other K.

1. **Planckian chromaticity** by the cubic approximation of Kim et al. (2002),
   with T = K:

   ```text
   x = a1 / T^3 + a2 / T^2 + a3 / T + a4
   y = b1 x^3 + b2 x^2 + b3 x + b4
   ```

   | Range | a1 | a2 | a3 | a4 |
   |---|---|---|---|---|
   | T < 4000 | -0.2661239e9 | -0.2343589e6 | 0.8776956e3 | 0.179910 |
   | T ≥ 4000 | -3.0258469e9 | 2.1070379e6 | 0.2226347e3 | 0.240390 |

   | Range | b1 | b2 | b3 | b4 |
   |---|---|---|---|---|
   | T < 2222 | -1.1063814 | -1.34811020 | 2.18555832 | -0.20219683 |
   | 2222 ≤ T < 4000 | -0.9549476 | -1.37418593 | 2.09137015 | -0.16748867 |
   | T ≥ 4000 | 3.0817580 | -5.87338670 | 3.75112997 | -0.37001483 |

   The first rows are used down to 1000 K, below Kim et al.'s published range.

2. **xy to XYZ** with Y = 1: X = x / y, Y = 1, Z = (1 − x − y) / y.
3. **XYZ to linear sRGB** with the matrix M⁻¹ of
   [section 8.8](#88-constants), then every negative channel set to 0.
4. **Encode** each channel with the sRGB transfer function of
   [section 8.8](#88-constants). Call the result E(K).
5. **Normalize.** V = E(K) / E(`rgb_white_kelvin`), channel by channel. Then
   W(K) = V / max(V).

### 8.6 HSBK and RGB

Brightness works on gamma-encoded values, as HSV does, not in linear light.
This makes HSBK and RGB exact inverses for saturated colors.

**HSBK to RGB.** With h = hue, s = saturation / 100 and b = brightness / 100:

```text
rgb = 255 × b × ((1 − s) × W(kelvin) + s × H(h))
```

H(h) is the fully saturated sRGB hue at full value, the standard HSV
conversion with saturation 1 and value 1:

```text
h6 = (h / 60) mod 6;  i = floor(h6);  f = h6 − i
i = 0: (1, f, 0)       i = 1: (1 − f, 1, 0)    i = 2: (0, 1, f)
i = 3: (0, 1 − f, 1)   i = 4: (f, 0, 1)        i = 5: (1, 0, 1 − f)
```

With s = 1 this is exactly HSV.

**RGB to HSBK.** Through HSV on r, g, b = red / 255, green / 255, blue / 255,
with kelvin = `rgb_white_kelvin`. It doesn't try to recover any other white
temperature.

```text
v = max(r, g, b);  m = min(r, g, b)
saturation = 0 if v == 0 else (v − m) / v × 100
brightness = v × 100
hue = 0 if v == m, else 60 × h' mod 360, where
  h' = (g − b) / (v − m)       if r == v
  h' = 2 + (b − r) / (v − m)   else if g == v
  h' = 4 + (r − g) / (v − m)   otherwise
```

**RGB to xy and xy to RGB.** See [section 8.7](#87-xy).

Output conversions go through real-valued RGB: HSBK to xy is HSBK to RGB,
then RGB to xy.

### 8.7 xy

These conversions follow Home Assistant's `color_xy_brightness_to_RGB` and
`color_RGB_to_xy_brightness`, with their Wide RGB D65 matrices and gamma, and
without their rounding and truncation. No lamp gamut is applied.

**xy to RGB at full brightness:**

```text
if y < 1e-11: y = 1e-11
Y = 1;  X = (Y / y) × x;  Z = (Y / y) × (1 − x − y)
r =  1.656492 X − 0.354851 Y − 0.255038 Z
g = −0.707196 X + 1.655397 Y + 0.036152 Z
b =  0.051713 X − 0.121364 Y + 1.011530 Z
each channel c: c = 12.92 c if c ≤ 0.0031308, else 1.055 c^(1/2.4) − 0.055
each channel c: c = max(0, c)
if max(r, g, b) > 1: divide each channel by max(r, g, b)
RGB = 255 × (r, g, b)
```

Home Assistant guards only `y == 0`. Raising every `y` below `1e-11` to
`1e-11` keeps `1 / y` finite for tiny and subnormal `y`, so no channel
becomes NaN or infinite.

Out-of-gamut colors are brought into range by this procedure itself. The
"never clamped" rule of [section 7](#7-color-input-forms) applies to input
ranges, not to this.

**RGB to xy:**

```text
R, G, B = the red, green and blue values / 255, each decoded:
  c = ((c + 0.055) / 1.055)^2.4 if c > 0.04045, else c / 12.92
X = 0.664511 R + 0.154324 G + 0.162028 B
Y = 0.283881 R + 0.668433 G + 0.047685 B
Z = 0.000088 R + 0.072310 G + 0.986039 B
x = X / (X + Y + Z);  y = Y / (X + Y + Z)
brightness = max(red, green, blue) / 255 × 100
```

Black (X + Y + Z = 0) is output as the D65 white point, x = 0.3127 and
y = 0.3290, at brightness 0. Because xy brightness is the brightest channel,
xy output reads back as the same color within tolerance.

### 8.8 Constants

**sRGB transfer function** (IEC 61966-2-1):

```text
encode(c) = 12.92 c                  if c ≤ 0.0031308
          = 1.055 c^(1/2.4) − 0.055  otherwise
decode(c) = c / 12.92                if c ≤ 0.04045
          = ((c + 0.055) / 1.055)^2.4 otherwise
```

**Linear sRGB to XYZ (M), D65:**

```text
| 0.4124564  0.3575761  0.1804375 |
| 0.2126729  0.7151522  0.0721750 |
| 0.0193339  0.1191920  0.9503041 |
```

**XYZ to linear sRGB (M⁻¹), D65:**

```text
|  3.2404542  -1.5371385  -0.4985314 |
| -0.9692660   1.8760108   0.0415560 |
|  0.0556434  -0.2040259   1.0572252 |
```

**D65 white point:** x = 0.3127, y = 0.3290.

**CIELAB reference white:** (Xn, Yn, Zn) = (0.95047, 1.0, 1.08883).

**Rounding:** every integer output (RGB channels, blended kelvin, kelvin from
mireds) is rounded half to even.

### 8.9 Closeness

Closeness between two colors in any model is measured in CIELAB. A color is
converted to real-valued RGB ([section 8.6](#86-hsbk-and-rgb)), decoded to
linear sRGB, converted to XYZ with M, and then to L\*a\*b\* with the reference
white above:

```text
f(t) = t^(1/3)                 if t > (6/29)^3
     = t / (3 (6/29)^2) + 4/29  otherwise
L* = 116 f(Y / Yn) − 16
a* = 500 (f(X / Xn) − f(Y / Yn))
b* = 200 (f(Y / Yn) − f(Z / Zn))
```

The distance is ΔE CIEDE2000, as defined by Sharma, Wu and Dalal (2005), with
kL = kC = kH = 1. Closeness is used by text previews. The preview algorithm
itself is not part of this specification: any preview that reads back within
tolerance is valid.

## 9. Versioning

This document is LED Zone Notation 1.0-draft, the draft of version 1.0. A
minor version adds to the notation
(a new color form, a new operator). A major version changes the meaning of
existing notation. Releases of a reader move independently of the notation
version.

- A request MAY carry `notation_version`. When it is absent, the request is
  version `"1.0"`. That stays true in every later version, so a hand-written
  1.x pattern never needs it, and any 2.0 pattern must declare its version.
- A reader MUST reject a request whose major version differs from its own with
  `unsupported_notation_version`, naming both versions. Major versions are
  compared as integers.
- A reader MUST accept a request with a newer minor version in the same major
  version. Anything the reader doesn't recognize then fails as usual, with the
  same error code, and the error message SHOULD note that the pattern declares
  a newer minor version than the reader supports. Minor versions only add, so
  a pattern that doesn't use the additions still works.
- Everything a reader writes in this notation SHOULD carry `notation_version`,
  so a round trip keeps it.

## 10. Errors

Every error has:

- `code`: a stable snake_case string from the table below;
- `field`: `pixels`, `palette`, `colors`, `gradient`, `segments`,
  `dimensions`, or `null`;
- `row` and `column`, whole numbers counted from 0, or `null`;
- `key`: the palette key or field name concerned, or `null`;
- `placeholders`: a mapping from names to strings, the values used in the
  message. Their exact text is informative.

Each code belongs to one of three classes:

- `NotationError`: bad syntax or structure in the request, `pixels`,
  `gradient`, `segments` or the dimensions;
- `ColorError`: a color that is unknown, ambiguous, invalid or out of range;
- `FitError`: a pattern that doesn't fit the dimensions.

**First error wins**, in a fixed order, so the same bad input always gives the
same error:

1. the request structure ([section 2](#2-requests)): `invalid_request`, then
   `notation_version` (`invalid_notation_version`, then
   `unsupported_notation_version`), then `unknown_field`, then the form count,
   then the form field types;
2. the palette, in its own key order, each key before its value;
3. rows from top to bottom, and within a row, columns from left to right;
4. `colors` entries, `gradient` stops or segments in order;
5. at output: the dimensions, then the row count (`pixels`) or the color
   count (`colors`), then rows from top to bottom, then segments in order.

For color errors, `field` names where the color is. In the palette, `key` is
the palette key. In `colors`, `gradient` and `segments`, `column` is the
entry's index in its array.

| Code | Class | Stage | Field | Row, column, key | Placeholders |
|---|---|---|---|---|---|
| `invalid_request` | NotationError | parse | `null`, or the form field with the wrong type | — | `expected` |
| `no_form` | NotationError | parse | `null` | — | — |
| `multiple_forms` | NotationError | parse | `null` | — | `forms` |
| `unknown_field` | NotationError | parse | `null` | key: the field | `field` |
| `pixels_without_palette` | NotationError | parse | `pixels` | — | — |
| `palette_without_pixels` | NotationError | parse | `palette` | — | — |
| `invalid_notation_version` | NotationError | parse | `null` | — | `declared` |
| `unsupported_notation_version` | NotationError | parse | `null` | — | `declared`, `supported` |
| `invalid_palette_key` | NotationError | parse | `palette` | key | `key` |
| `unknown_palette_key` | NotationError | parse | `pixels` | row, column, key | `row`, `column`, `key` |
| `empty_row` | NotationError | parse | `pixels` | row | `row` |
| `slash_needs_letter` | NotationError | parse | `pixels` | row, column | `row`, `column` |
| `dash_needs_zone` | NotationError | parse or output | `pixels` | row, column | `row`, `column` |
| `blend_needs_letters` | NotationError | parse or output | `pixels` | row, column | `row`, `column` |
| `blend_beside_keep` | NotationError | parse or output | `pixels` | row, column | `row`, `column` |
| `star_not_last` | NotationError | parse | `pixels` | row, column | `row`, `column` |
| `stretch_before_star` | NotationError | parse | `pixels` | row, column | `row`, `column` |
| `seam_gap_on_linear` | NotationError | output | `pixels` | row, column | `row`, `column` |
| `nothing_to_repeat` | NotationError | parse or output | `pixels` | row, column | `row`, `column` |
| `empty_gradient` | NotationError | parse | `gradient` | — | — |
| `keep_in_gradient` | NotationError | parse | `gradient` | column | `index` |
| `invalid_segment` | NotationError | parse or output | `segments` | column | `index` |
| `invalid_dimensions` | NotationError | output | `dimensions` | — | `dimensions` |
| `invalid_color` | ColorError | parse | where the color is | key or column | `value`, `component` |
| `unknown_color` | ColorError | parse | where the color is | key or column | `value` |
| `ambiguous_color` | ColorError | parse | where the color is | key or column | `value` |
| `out_of_range` | ColorError | parse | where the color is | key or column | `component`, `value`, `min`, `max` |
| `conflicting_brightness` | ColorError | parse | where the color is | key or column | — |
| `row_count_mismatch` | FitError | output | `pixels` | — | `expected`, `actual` |
| `row_too_long` | FitError | output | `pixels` | row | `row`, `needed`, `width` |
| `row_too_short` | FitError | output | `pixels` | row | `row`, `needed`, `width` |
| `wrong_color_count` | FitError | output | `colors` | — | `expected`, `actual` |

For `invalid_color`, `component` is the component at fault, or the empty
string when the color as a whole is at fault. For `row_too_long` and
`row_too_short`, `needed` is the number of fixed zones in the row.

## 11. Conformance

A conforming reader gives the same layout as every other conforming reader for
the same request, dimensions, layout and color mode: which zone gets which
color, which gets a blend, and which is left as is. It raises the same error
codes, with the same `field`, `row` and `column`.

Colors are floating point, and powers and matrix arithmetic can differ in the
last bit between languages. So colors are compared within these tolerances:

| Component | Tolerance |
|---|---|
| hue, saturation, brightness | ±0.01 |
| kelvin | ±1 |
| RGB channels | ±1 |
| x, y | ±0.0001 |

Layout (which zone is which color, blend or leave as is) and error codes are
compared exactly.

### 11.1 Case files

The conformance cases live in `spec/conformance/` in the reference
repository, <https://github.com/Djelibeybi/LED-Zone-Notation>, as JSON files.
Each file is:

```json
{"notation_version": "1.0", "cases": [ ... ]}
```

Each case is:

```json
{
  "name": "stretch-proportional",
  "description": "A--B----C shares 13 leftover zones 4:9 by largest remainder",
  "input": {
    "data": {"pixels": ["A--B----C"], "palette": {"A": "#ff0000", "B": "#00ff00", "C": "#0000ff"}},
    "color_mode": "rgb",
    "options": {},
    "dimensions": "16x1",
    "layout": "linear",
    "output_color_mode": "rgb"
  },
  "expect": {"rows": [[[255, 0, 0], [255, 0, 0], "..."]]}
}
```

- `name` is unique within its file.
- `input.data` is the request.
- `input.color_mode` is the reader's color mode, and `input.options` holds model
  options by name ([section 8.2](#82-model-options)); an empty object means
  the defaults.
- `input.dimensions` is `WxH`, `input.layout` is `linear` or `loop`, and
  `input.output_color_mode` is `hsbk`, `rgb` or `xy`.
- `expect` is either:
  - `{"rows": [...]}`: the zones, one array per row, each zone written as an
    HSBK object `{"hue", "saturation", "brightness", "kelvin"}`, an RGB array
    `[r, g, b]`, an xy object `{"x", "y", "brightness"}`, or `null` for leave
    as is; or
  - `{"error": {"code", "field", "row", "column"}}`: the error, from either
    stage, where `field`, `row` and `column` may be `null`.

A reader runs a case by configuring itself with the color mode and the
options, parsing `data`, and outputting at the dimensions, layout and output
color mode. Every case in every file MUST pass.
