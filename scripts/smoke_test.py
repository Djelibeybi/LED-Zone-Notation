"""Smoke-test an installed led-zone-notation, such as a freshly built wheel.

Run it with the Python of the environment to test, in isolated mode, from
outside the repository, so the source tree can't stand in for the install:

    python -I scripts/smoke_test.py
"""

import json

import led_zone_notation
from led_zone_notation import ZoneNotation, ZoneNotationError


def main() -> None:
    """Parse, output, describe and render one pattern, and check one error."""
    zn = ZoneNotation("hsbk")
    pattern = zn.parse({"pixels": ["R~~B"], "palette": {"R": "red", "B": "blue"}})
    zones = pattern.output(dimensions="4x1", color_type="rgb")
    assert [zone is not None for zone in zones.flat()] == [True] * 4
    text = pattern.output(dimensions="4x1", format="json")
    assert json.loads(text)["width"] == 4
    preview = zn.describe(zones)
    assert preview.pixels == ("R~~B",), preview
    assert zn.render(zones).startswith("<svg")
    assert zn.render(zones, image="png").startswith(b"\x89PNG")
    try:
        zn.parse({"colors": ["sparkly"]})
    except ZoneNotationError as err:
        assert err.code == "unknown_color"
    else:
        raise AssertionError("expected unknown_color")
    print(f"led-zone-notation {led_zone_notation.__version__}: OK")


if __name__ == "__main__":
    main()
