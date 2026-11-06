"""Property tests: previews and conversions that round-trip."""

from hypothesis import given, settings
from hypothesis import strategies as st

from led_zone_notation import HSBK, ZoneNotation
from led_zone_notation.colors.convert import (
    delta_e_2000,
    hsbk_to_rgbf,
    rgbf_to_hsbk,
    to_lab,
)

# Deterministic in CI: the same examples every run, and no example database.
PROPERTY = settings(max_examples=150, derandomize=True, database=None)

zn = ZoneNotation("hsbk")
WHITE_KELVIN = zn.options.rgb_white_kelvin

hsbk_colors = st.builds(
    HSBK,
    hue=st.floats(0, 360, allow_nan=False),
    saturation=st.floats(0, 100, allow_nan=False),
    brightness=st.floats(0, 100, allow_nan=False),
    kelvin=st.integers(1500, 9000),
)


@st.composite
def zone_grids(draw: st.DrawFn) -> tuple[int, int, list[HSBK | None]]:
    width = draw(st.integers(1, 40))
    height = draw(st.integers(1, 2))
    colors = draw(st.lists(hsbk_colors, min_size=1, max_size=6, unique=True))
    choices: list[HSBK | None] = [*colors, None]
    zones = draw(
        st.lists(
            st.sampled_from(choices), min_size=width * height, max_size=width * height
        )
    )
    return width, height, zones


@PROPERTY
@given(zone_grids())
def test_preview_reads_back_within_delta_e_1(
    grid: tuple[int, int, list[HSBK | None]],
) -> None:
    width, height, zones = grid
    preview = zn.describe(zones, dimensions=(width, height))
    back = zn.parse(preview.to_dict()).output(dimensions=(width, height)).flat()
    for original, read in zip(zones, back, strict=True):
        if original is None or read is None:
            assert original is read
            continue
        assert isinstance(read, HSBK)
        distance = delta_e_2000(
            to_lab(original, WHITE_KELVIN), to_lab(read, WHITE_KELVIN)
        )
        assert distance <= 1.0


zn_rgb = ZoneNotation("rgb")


@PROPERTY
@given(zone_grids())
def test_rgb_preview_reads_back_within_delta_e_1_before_rounding(
    grid: tuple[int, int, list[HSBK | None]],
) -> None:
    # In the rgb color mode the default palette is 8-bit "#rrggbb", which can
    # move a zone past ΔE 1. The promise is for the values before that
    # rounding, so write the palette as HSBK, which is never rounded.
    width, height, zones = grid
    preview = zn_rgb.describe(zones, dimensions=(width, height), color_mode="hsbk")
    back = (
        zn_rgb.parse(preview.to_dict())
        .output(dimensions=(width, height), color_mode="hsbk")
        .flat()
    )
    for original, read in zip(zones, back, strict=True):
        if original is None or read is None:
            assert original is read
            continue
        assert isinstance(read, HSBK)
        distance = delta_e_2000(
            to_lab(original, WHITE_KELVIN), to_lab(read, WHITE_KELVIN)
        )
        assert distance <= 1.0


# Far-apart colors: none of them is near a blend of two others.
FIXED = {
    "R": {"hue": 0, "saturation": 100},
    "G": {"hue": 120, "saturation": 100},
    "B": {"hue": 240, "saturation": 100},
    "K": {"brightness": 0},
}


@st.composite
def fixed_rows(draw: st.DrawFn) -> tuple[str, int]:
    """Return a row of letters and fixed widths, and its number of zones."""
    keys = draw(st.lists(st.sampled_from(sorted(FIXED)), min_size=1, max_size=12))
    slashes = [draw(st.integers(0, 3)) for _ in keys]
    row = "".join(key + "/" * n for key, n in zip(keys, slashes, strict=True))
    return row, sum(max(1, n) for n in slashes)


@PROPERTY
@given(fixed_rows())
def test_letters_and_fixed_widths_round_trip_exactly(fixed: tuple[str, int]) -> None:
    row, width = fixed
    pattern = zn.parse({"pixels": [row], "palette": FIXED})
    zones = pattern.output(dimensions=(width, 1))
    preview = pattern.describe(dimensions=(width, 1))
    back = zn.parse(preview.to_dict()).output(dimensions=(width, 1))
    assert back.rows == zones.rows


def _hue_gap(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


@PROPERTY
@given(st.floats(0, 360, allow_nan=False), st.floats(1, 100, allow_nan=False))
def test_saturated_hsbk_round_trips_through_rgb(hue: float, brightness: float) -> None:
    color = HSBK(hue, 100, brightness, 3500)
    back = rgbf_to_hsbk(hsbk_to_rgbf(color, WHITE_KELVIN), WHITE_KELVIN)
    assert _hue_gap(back.hue, hue) < 1e-9
    assert abs(back.saturation - 100) < 1e-9
    assert abs(back.brightness - brightness) < 1e-9


@PROPERTY
@given(st.floats(0, 360, allow_nan=False), st.floats(0, 100, allow_nan=False))
def test_rgb_white_round_trips_through_rgb(hue: float, brightness: float) -> None:
    color = HSBK(hue, 0, brightness, WHITE_KELVIN)
    back = rgbf_to_hsbk(hsbk_to_rgbf(color, WHITE_KELVIN), WHITE_KELVIN)
    assert back.saturation == 0
    assert back.kelvin == WHITE_KELVIN
    assert abs(back.brightness - brightness) < 1e-9


@st.composite
def fade_patterns(draw: st.DrawFn) -> tuple[dict[str, object], int]:
    """Return a one-row `pixels` request with fades, runs and keeps."""
    colors = draw(st.lists(hsbk_colors, min_size=2, max_size=4, unique=True))
    palette = {key: c.to_dict() for key, c in zip("ABCD", colors, strict=False)}
    keys = sorted(palette)
    parts = [draw(st.sampled_from(keys))]
    for _ in range(draw(st.integers(0, 5))):
        gap = draw(st.sampled_from(["~", "-", "?", ""]))
        parts.append(gap * draw(st.integers(1, 6)) + draw(st.sampled_from(keys)))
    row = "".join(parts)
    return {"pixels": [row], "palette": palette}, len(row)


@PROPERTY
@given(fade_patterns())
def test_fades_read_back_within_delta_e_1(
    request: tuple[dict[str, object], int],
) -> None:
    data, width = request
    zones = zn.parse(data).output(dimensions=(width, 1)).flat()
    preview = zn.describe(zones, dimensions=(width, 1))
    back = zn.parse(preview.to_dict()).output(dimensions=(width, 1)).flat()
    for original, read in zip(zones, back, strict=True):
        if original is None or read is None:
            assert original is read
            continue
        assert isinstance(original, HSBK) and isinstance(read, HSBK)
        distance = delta_e_2000(
            to_lab(original, WHITE_KELVIN), to_lab(read, WHITE_KELVIN)
        )
        assert distance <= 1.0
