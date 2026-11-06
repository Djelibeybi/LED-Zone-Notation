"""The docs examples parse, render and embed correctly."""

import importlib.util
import re
from pathlib import Path

import pytest
import yaml

from led_zone_notation import ZoneNotation, ZoneNotationError

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "docs" / "site" / "examples"
PAGES = ROOT / "docs" / "site"


def _load_script():
    spec = importlib.util.spec_from_file_location(
        "build_doc_images", ROOT / "scripts" / "build_doc_images.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_doc_example_parses_and_renders() -> None:
    examples = sorted(EXAMPLES.glob("*.yaml"))
    assert len(examples) >= 12
    for path in examples:
        ex = yaml.safe_load(path.read_text())
        svg = (
            ZoneNotation(ex["color_type"])
            .parse(ex["data"])
            .render(
                dimensions=ex["dimensions"],
                layout=ex.get("layout", "linear"),
                annotate=True,
            )
        )
        assert svg.startswith("<svg")


def test_build_script_writes_one_svg_per_example(tmp_path: Path) -> None:
    for path in EXAMPLES.glob("*.yaml"):
        (tmp_path / path.name).write_text(path.read_text())
    written = _load_script().build(tmp_path)
    assert [p.stem for p in written] == [
        p.stem for p in sorted(EXAMPLES.glob("*.yaml"))
    ]
    assert all(p.read_text().startswith("<svg") for p in written)


def test_every_example_is_used_and_every_embed_exists() -> None:
    pages = [*PAGES.glob("*.md"), *PAGES.glob("*/*.md")]
    text = "\n".join(p.read_text() for p in pages)
    used = set(re.findall(r"examples/([a-z0-9-]+)\.yaml:request", text))
    shown = set(re.findall(r"examples/([a-z0-9-]+)\.svg", text))
    names = {p.stem for p in EXAMPLES.glob("*.yaml")}
    assert used <= names and shown <= names
    assert shown == names
    # These only re-fit a request that a sibling example already shows.
    image_only = {"repeat-narrow", "tie-none"}
    assert names - used == image_only


@pytest.mark.parametrize("path", sorted(EXAMPLES.glob("*.yaml")), ids=lambda p: p.stem)
def test_example_has_a_request_section(path: Path) -> None:
    lines = path.read_text().splitlines()
    assert any("[start:request]" in line for line in lines)
    assert any("[end:request]" in line for line in lines)


# One request per error code that gives the example message in errors.md:
# (request, dimensions, layout).
_P = {"A": "red", "B": "blue"}
_ERROR_EXAMPLES: dict[str, tuple[object, str, str]] = {
    "invalid_request": ([], "1x1", "linear"),
    "no_form": ({}, "1x1", "linear"),
    "multiple_forms": ({"colors": [], "gradient": ["red"]}, "1x1", "linear"),
    "unknown_field": ({"sparkle": 1, "colors": []}, "1x1", "linear"),
    "pixels_without_palette": ({"pixels": ["A"]}, "1x1", "linear"),
    "palette_without_pixels": ({"palette": _P}, "1x1", "linear"),
    "invalid_notation_version": (
        {"colors": [], "notation_version": "v1"},
        "1x1",
        "linear",
    ),
    "unsupported_notation_version": (
        {"colors": [], "notation_version": "2.0"},
        "1x1",
        "linear",
    ),
    "invalid_palette_key": (
        {"pixels": ["A"], "palette": {"-": "red"}},
        "1x1",
        "linear",
    ),
    "unknown_palette_key": ({"pixels": ["AX"], "palette": _P}, "2x1", "linear"),
    "empty_row": ({"pixels": [""], "palette": _P}, "1x1", "linear"),
    "slash_needs_letter": ({"pixels": ["-/"], "palette": _P}, "2x1", "linear"),
    "dash_needs_zone": ({"pixels": ["A~-B"], "palette": _P}, "4x1", "linear"),
    "blend_needs_letters": ({"pixels": ["~A-"], "palette": _P}, "3x1", "loop"),
    "blend_beside_keep": ({"pixels": ["~A?"], "palette": _P}, "3x1", "loop"),
    "star_not_last": ({"pixels": ["A*B"], "palette": _P}, "3x1", "linear"),
    "stretch_before_star": ({"pixels": ["A-B*"], "palette": _P}, "4x1", "linear"),
    "seam_gap_on_linear": ({"pixels": ["~A"], "palette": _P}, "2x1", "linear"),
    "nothing_to_repeat": ({"pixels": ["-"], "palette": _P}, "1x1", "loop"),
    "empty_gradient": ({"gradient": []}, "1x1", "linear"),
    "keep_in_gradient": ({"gradient": ["red", "use_current"]}, "1x1", "linear"),
    "invalid_segment": (
        {"segments": [{"start": 0, "end": 0, "color": "red"}]},
        "1x1",
        "linear",
    ),
    "invalid_dimensions": ({"colors": ["red"]}, "0x5", "linear"),
    "invalid_color": ({"colors": ["#ggg"]}, "1x1", "linear"),
    "unknown_color": ({"colors": ["sparkly"]}, "1x1", "linear"),
    "ambiguous_color": ({"colors": [[1, 2]]}, "1x1", "linear"),
    "out_of_range": ({"colors": [{"hue": 400}]}, "1x1", "linear"),
    "conflicting_brightness": (
        {"colors": [{"rgb_color": [1, 2, 3], "brightness": 1, "brightness_pct": 1}]},
        "1x1",
        "linear",
    ),
    "row_count_mismatch": ({"pixels": ["A", "B"], "palette": _P}, "1x3", "linear"),
    "row_too_long": ({"pixels": ["ABA"], "palette": _P}, "2x1", "linear"),
    "row_too_short": ({"pixels": ["A///B"], "palette": _P}, "5x1", "linear"),
    "wrong_color_count": ({"colors": ["red", "blue", "lime"]}, "4x1", "linear"),
}


def _error_table() -> dict[str, str]:
    """Return each code in errors.md with its example message."""
    table: dict[str, str] = {}
    for line in (PAGES / "errors.md").read_text().splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
        if len(cells) == 7 and re.fullmatch(r"`[a-z_]+`", cells[0]):
            table[cells[0].strip("`")] = cells[-1]
    return table


def test_errors_md_example_messages_are_the_real_text() -> None:
    table = _error_table()
    assert set(table) == set(_ERROR_EXAMPLES)
    for code, (data, dimensions, layout) in _ERROR_EXAMPLES.items():
        with pytest.raises(ZoneNotationError) as info:
            ZoneNotation("rgb").parse(data).output(  # type: ignore[arg-type]
                dimensions=dimensions,
                layout=layout,  # type: ignore[arg-type]
            )
        assert info.value.code == code
        assert str(info.value) == table[code], code
