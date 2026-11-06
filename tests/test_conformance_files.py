"""Structural checks for the language-neutral conformance case files."""

import json
import pathlib

CASES = pathlib.Path(__file__).parent.parent / "spec" / "conformance"


def test_every_case_file_is_well_formed() -> None:
    files = sorted(CASES.glob("*.json"))
    assert files
    for path in files:
        doc = json.loads(path.read_text())
        assert doc["notation_version"] == "1.0"
        names = [c["name"] for c in doc["cases"]]
        assert len(names) == len(set(names)), path
        for case in doc["cases"]:
            assert set(case) >= {"name", "description", "input", "expect"}
            assert set(case["input"]) == {
                "data",
                "color_mode",
                "options",
                "dimensions",
                "layout",
                "output_color_mode",
            }
            assert set(case["expect"]) in ({"rows"}, {"error"})
