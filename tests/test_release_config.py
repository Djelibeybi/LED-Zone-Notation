"""Check the release-please files point at the places release-please edits."""

import json
import pathlib
import re

import led_zone_notation

ROOT = pathlib.Path(__file__).parent.parent


def test_release_please_config() -> None:
    config = json.loads((ROOT / "release-please-config.json").read_text())
    assert config["release-type"] == "python"
    assert config["initial-version"] == "0.1.0"
    assert config["changelog-path"] == "docs/site/changelog.md"
    extra = config["packages"]["."]["extra-files"]
    assert {"type": "generic", "path": "src/led_zone_notation/__init__.py"} in extra
    manifest = json.loads((ROOT / ".release-please-manifest.json").read_text())
    assert isinstance(manifest, dict)


def test_version_marker_is_where_release_please_looks() -> None:
    init = (ROOT / "src/led_zone_notation/__init__.py").read_text()
    assert re.search(
        r'^__version__ = "[^"]+"  # x-release-please-version$', init, re.MULTILINE
    )
    assert re.fullmatch(r"\d+\.\d+\.\d+", led_zone_notation.__version__)
