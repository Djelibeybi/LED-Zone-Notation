# LED Zone Notation

A device-neutral notation for the colors across the zones of LED strips and
matrices, with a standard-library-only Python reader.

Think of it as a musical score for flashing RGB lights. The score is written
once and doesn't know the instrument. The reader turns it into parts for a
specific instrument: this many zones, this color model.

## Example

This shows the planned API. It is illustrative until the library lands.

```python
from led_zone_notation import ZoneNotation

pattern = ZoneNotation("rgb").parse({"pixels": ["R~~B"], "palette": {...}})
zones = pattern.output(dimensions="4x1")
```

## Documentation

- [Documentation](https://djelibeybi.github.io/LED-Zone-Notation/)
- [SPEC.md](SPEC.md), the notation specification

## Credits

- [keezppc/hass-lifx-mirror](https://github.com/keezppc/hass-lifx-mirror) (MIT)
  for the `colors`, `gradient` and `segments` forms.
- XPM for the text picture form.

## License

UPL-1.0. See [LICENSE](LICENSE).
