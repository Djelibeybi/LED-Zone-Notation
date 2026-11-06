# LED Zone Notation

LED Zone Notation is a written notation for the colors across the zones of an
LED light, such as a strip, a ring or a matrix. You write a pattern in text
that you can read at a glance, and a reader turns it into exact colors, in
zone order, for whatever drives the LEDs.

Think of it as a musical score for flashing RGB lights. The score is written
once and doesn't know the instrument. The reader turns it into parts for a
specific instrument: this many zones, this color model.

```yaml
pixels:
  - "R~~~~~~B"
palette:
  R: red
  B: blue
```

This pattern fades from red to blue across a row. Fit it to a strip of 8
zones, or 82, and it still fades from red at one end to blue at the other.

There are two parts:

- **The notation**, defined in the [specification](spec.md) independently of
  any programming language, with its own version number. Readers can be
  written in any language and checked against the same conformance cases.
- **The Python library**, `led-zone-notation`, the reference reader. It has
  no dependencies outside the standard library.

## Who is this for

LED Zone Notation is for anyone building an LED strip or matrix controller, an
animation tool or a user interface who wants people to describe patterns in
text that is easy to read and has exactly one meaning.

- **People writing patterns** get a picture in text: in YAML, a pattern looks
  like the light.
- **Developers** get one parser that accepts many common ways of writing a
  color (hex, CSS names, HSBK, RGB, CIE 1931 xy and Home Assistant's light
  keys) and gives the same zones every time.
- **Other readers** get a language-neutral specification and conformance
  cases, so a reader in C or JavaScript gives the same result as this one.

The library runs on an ordinary computer and produces data that is then sent
to the controller. It knows nothing about any device, vendor or integration,
and it does not run on the microcontroller itself.

## Install

The library needs Python 3.11 or later.

With uv:

```bash
uv add led-zone-notation
```

With pip:

```bash
pip install led-zone-notation
```

## Next steps

- Start with the [tutorial](tutorial.md).
- Read the [specification](spec.md) if you are writing a reader of your own.
