"""The docs examples parse, render and embed correctly."""

import importlib.util
import re
from pathlib import Path

import pytest
import yaml

from led_zone_notation import ZoneNotation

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
