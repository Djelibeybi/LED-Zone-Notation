# Loops

Some lights have no ends. Each row of a Mirror ring light is a ring, and each
row of a lantern is a band round a cylinder: the last zone sits right next to
the first. Fit a pattern to these lights with the **`loop`** layout, so that
the join between the last zone and the first, the **seam**, gets the same care
as every other part of the row. The normative rules are in
[SPEC.md section 5](../spec.md).

Use `linear` for strips, where the ends are far apart, and `loop` for rings
and cylinders. Only the rules where the seam matters change:

- a `pixels` row can blend or repeat across the seam;
- a `gradient` runs round the ring and back to its first stop;
- a segment can wrap across the seam.

`colors` is the same on both layouts.

## The seam gap

On a loop, a `pixels` row can end with a `~` run, start with one, or both.
Together these runs are one **seam gap**: a blend from the row's last letter,
round the seam, to its first letter.

```yaml
--8<-- "docs/site/examples/loop-seam.yaml:request"
```

![A ring of 9 zones: red, lime and blue, with a seam gap from blue back to red](../examples/loop-seam.svg)

This row has three gaps, each of weight 2: R to G, G to B, and the seam gap
from B back to R, made of the trailing `~` (weight 1) and the leading `~`
(weight 1). On a ring of 9 zones each gap gets 2 zones. The seam gap's two
zones are split between its parts: the last zone of the row is a third of the
way from B to R, and the first zone is two thirds of the way.

```text
B→R ⅔   R   R→G ⅓   R→G ⅔   G   G→B ⅓   G→B ⅔   B   B→R ⅓
```

The seam gap shares the leftover with the other gaps like any gap, using its
whole weight. Its zones are then split between its trailing part and its
leading part by their weights, and a tie goes to the trailing part. A row that
only ends with `~`, such as `RGB~`, puts all of the seam gap at the end of the
row. A row that only starts with `~` puts all of it at the start.

On a ring of 1 zone, `R~` is just R: the seam gap gets no zones, as any gap
can.

## A leading `-`

On a loop, a row can also start with a `-` run. It repeats the row's last
letter, which sits before it across the seam.

```yaml
--8<-- "docs/site/examples/loop-dash.yaml:request"
```

On 5 zones the leading `-` (weight 1) gets 1 zone and `--` (weight 2) gets 2.
The leading `-` repeats the blue that sits before it across the seam:

![A ring of 5 zones: blue, red, red, red, blue](../examples/loop-dash.svg)

The leading `-` repeats the last **letter**, so a `?` after it is skipped:
`-R?` on 4 zones is R, R, R and one zone left as is.

## Loop-only errors

These are raised when the pattern is fitted to a loop, with `field` set to
`pixels`. They are `NotationError`s, like `seam_gap_on_linear` on a linear
layout. They apply only to a row that passed every check made when the request
was parsed, so `~?` is still `blend_beside_keep` at column 0, from parsing,
even though it has no letter. The checks are made in this order:

| Code | Example | Why |
|---|---|---|
| `blend_needs_letters` | `~~`, `~-` | The row has `~` but no letter to blend. Column 0. |
| `blend_beside_keep` | `~RG?` | The leading `~` blends from the `?` across the seam. Column 0. |
| `blend_needs_letters` | `~RG-` | The leading `~` follows a `-` across the seam. Column 0. |
| `dash_needs_zone` | `~-R` | The `-` follows the leading `~`. At the `-`. |
| `dash_needs_zone` | `-R~` | The leading `-` follows the trailing `~` across the seam. Column 0. |
| `nothing_to_repeat` | `-?` | The leading `-` has no letter to repeat. Column 0. |
| `blend_beside_keep` | `?R~` | The trailing `~` blends into the `?` across the seam. At the last `~`. |

On a linear layout, every one of these rows is `seam_gap_on_linear` instead.

## Loop gradients

```yaml
--8<-- "docs/site/examples/loop-gradient.yaml:request"
```

On a loop, the stops are spread evenly round the ring, and the last stop
blends back into the first. The example works in HSBK, so the blends step
through hues. On a ring of 6 zones this is red, then the hues
60, 120, 180, 240 and 300: red to lime to blue, and back towards red. A
lantern band, or a Mirror ring, painted this way has no hard edge where its
ends meet.

![A ring of 6 zones painted with the gradient](../examples/loop-gradient.svg)

On a linear strip of 5 zones the same gradient ends on blue instead: the first
stop is on the first zone and the last stop on the last.

![A strip of 5 zones painted with the same gradient](../examples/gradient-form.svg)

## Wrapping segments

```yaml
--8<-- "docs/site/examples/loop-segments.yaml:request"
```

A segment whose `start` is greater than its `end` wraps across the seam. On a
loop of 10 zones this one covers the last zone and the first, the tenth of
the ring either side of the seam, and turns the rest off. Without wrapping,
lighting the zones either side of the seam would take two segments.

![A ring of 10 zones with the zones either side of the seam lit lime](../examples/loop-segments.svg)

On a linear layout, a wrapping segment is `invalid_segment`, with `column` set
to the segment's index, because a strip has no seam to wrap across.
