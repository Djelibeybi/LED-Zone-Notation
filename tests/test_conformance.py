"""Run every language-neutral conformance case in `spec/conformance/`."""

import json
import math
import pathlib
from typing import Any

import pytest

from led_zone_notation import ZoneNotation, ZoneNotationError

CASES = pathlib.Path(__file__).parent.parent / "spec" / "conformance"

# SPEC.md section 11: hue, saturation, brightness, kelvin, RGB and x, y.
TOLERANCES = {
    "hue": 0.01,
    "saturation": 0.01,
    "brightness": 0.01,
    "kelvin": 1,
    "x": 0.0001,
    "y": 0.0001,
}
RGB_TOLERANCE = 1


def _load() -> list[Any]:
    return [
        pytest.param(case, id=f"{path.stem}-{case['name']}")
        for path in sorted(CASES.glob("*.json"))
        for case in json.loads(path.read_text())["cases"]
    ]


def _run(case: dict[str, Any]) -> Any:
    spec = case["input"]
    pattern = ZoneNotation(spec["color_type"], **spec["options"]).parse(spec["data"])
    return pattern.output(
        dimensions=spec["dimensions"],
        layout=spec["layout"],
        color_type=spec["output_color_type"],
    )


def _assert_zone(actual: Any, expected: Any, where: str) -> None:
    if expected is None:
        assert actual is None, where
    elif isinstance(expected, list):
        assert isinstance(actual, list), where
        assert len(actual) == len(expected), where
        for got, want in zip(actual, expected, strict=True):
            assert abs(got - want) <= RGB_TOLERANCE, f"{where}: {actual} != {expected}"
    else:
        assert isinstance(actual, dict), where
        assert set(actual) == set(expected), where
        for key, want in expected.items():
            assert math.isclose(
                actual[key], want, rel_tol=0, abs_tol=TOLERANCES[key]
            ), f"{where}: {key} {actual[key]} != {want}"


@pytest.mark.parametrize("case", _load())
def test_conformance_case(case: dict[str, Any]) -> None:
    expect = case["expect"]
    if "error" in expect:
        with pytest.raises(ZoneNotationError) as info:
            _run(case)
        want = expect["error"]
        err = info.value
        assert (err.code, err.field, err.row, err.column) == (
            want["code"],
            want["field"],
            want["row"],
            want["column"],
        )
        return
    rows = _run(case).to_dict()["rows"]
    assert len(rows) == len(expect["rows"])
    for r, (got_row, want_row) in enumerate(zip(rows, expect["rows"], strict=True)):
        assert len(got_row) == len(want_row), f"row {r}"
        for c, (got, want) in enumerate(zip(got_row, want_row, strict=True)):
            _assert_zone(got, want, f"row {r}, column {c}")
