"""Render every docs example to an SVG with the library's own previews.

Each `docs/site/examples/<name>.yaml` holds a request (`data`) plus the
`dimensions`, `layout` and `color_mode` to fit it to. This script writes
`docs/site/examples/<name>.svg` next to it, drawn with `annotate=True`. The
SVGs are generated, so they are not committed: run this script before
`zensical build`.

Run it with `uv run scripts/build_doc_images.py`.
"""

import sys
from pathlib import Path

import yaml

from led_zone_notation import ZoneNotation

EXAMPLES = Path(__file__).resolve().parent.parent / "docs" / "site" / "examples"


def render_example(path: Path) -> str:
    """Return the annotated SVG for one example file."""
    try:
        example = yaml.safe_load(path.read_text(encoding="utf-8"))
        pattern = ZoneNotation(example["color_mode"]).parse(example["data"])
        return pattern.render(
            dimensions=example["dimensions"],
            layout=example.get("layout", "linear"),
            annotate=True,
        )
    except Exception as error:
        raise RuntimeError(f"{path.name}: {error}") from error


def build(directory: Path = EXAMPLES) -> list[Path]:
    """Write an SVG beside every example in `directory`, and return them."""
    sources = sorted(directory.glob("*.yaml"))
    wanted = {path.with_suffix(".svg") for path in sources}
    for stale in directory.glob("*.svg"):
        if stale not in wanted:
            stale.unlink()
    written: list[Path] = []
    for path in sources:
        target = path.with_suffix(".svg")
        target.write_text(render_example(path), encoding="utf-8")
        written.append(target)
    return written


if __name__ == "__main__":
    print(f"Wrote {len(build())} images to {EXAMPLES}", file=sys.stderr)
