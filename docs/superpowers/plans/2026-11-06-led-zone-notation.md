# LED Zone Notation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `led-zone-notation`, a standard-library-only Python reader for a separately versioned, language-neutral LED zone notation, with deterministic fitting, colour conversion, text and image previews, and documentation written alongside every feature.

**Architecture:** `ZoneNotation(color_type)` is a configured reader. `parse(data)` turns a request (`pixels`/`palette`, `colors`, `gradient` or `segments`) into an immutable `Pattern` with no dimensions. `Pattern.output(dimensions=…, layout=…, color_type=…, format=…)` fits it with integer-exact rules, resolves blends in the working model and converts to the output colour type. `describe` and `render` go the other way, producing a text preview and SVG or PNG images. `SPEC.md` plus JSON conformance cases define the notation for any reader.

**Tech Stack:** Python ≥ 3.11 (standard library only at runtime); uv, hatchling, pytest, pytest-cov, Hypothesis, ruff, pyright, prek; Zensical plus mkdocstrings-python for the docs site (as lifx-async); release-please release PRs; GitHub Actions with PyPI trusted publishing.

**Spec:** `docs/superpowers/specs/2026-11-06-led-zone-notation-design.md` (approved 2026-11-06). Read it before starting any task.

## Global Constraints

- US English in every name, docstring, comment, doc page, `SPEC.md` and commit message (`color`, `colors`, `color_type`).
- No runtime dependencies: `dependencies = []`. No I/O and no network in `src/`.
- `requires-python = ">=3.11"`. Fully typed; `py.typed` shipped; pyright in strict mode on `src/` must pass.
- Licence UPL-1.0 (copy `LICENSE` from [lifx-async](https://github.com/Djelibeybi/lifx-async/blob/main/LICENSE)).
- `NOTATION_VERSION = "1.0"`. `SPEC.md` title says "LED Zone Notation 1.0-draft" until package 1.0.0.
- Frozen, slotted dataclasses for every public result; no Pydantic.
- Every commit: conventional-commit message, `git commit -s` (sign-off). GPG signing is automatic. `docs/superpowers/` (this plan and the design) is committed, and stays off the docs site because the site builds from `docs/site`.
- **Docs first:** every task that adds or changes behavior updates `docs/site/` (and `SPEC.md` and conformance cases when the notation is affected) in the same commit. No task leaves its docs for later.
- Every `ZoneNotationError` carries `code`, `field`, `row`, `column`, `key` and `placeholders`; codes are stable snake_case and each one has a conformance or unit test.
- Scratch files go in the gitignored `.scratch/` folder at the repository root, never in a system temporary directory.
- Conformance tolerance: hue, saturation and brightness ±0.01; kelvin ±1; RGB ±1; xy ±0.0001. Layout (which zone is which colour, blend or `None`) and error codes compare exactly.

## Review Focus

1. **Palette keys and rows with multi-code-point characters** (emoji with variation selectors, combining accents): a key is exactly one code point. A row containing a character outside the palette, including half of a grapheme, raises `unknown_palette_key` naming the column, and nothing is silently mis-fitted. Tests: Task 7.
2. **Loose dimension strings** (`"8X8"`, `"8×8"`, `" 8x8"`, `"0x5"`, `"8x"`, `(8, 0)`, `(True, 2)`): `x`, `X` and `×` are accepted; whitespace, zero, negative, missing or bool parts raise `invalid_dimensions`. Tests: Task 8.
3. **Values that templating and YAML produce** (`hue: "120"`, `hue: true`, `saturation: null`, `kelvin: 3500.0`): numeric strings, bools and `None` raise `invalid_color` naming the component; `3500.0` is accepted as 3500, and `3500.5` raises `invalid_color` because kelvin must be whole. Tests: Task 5.
4. **NaN and infinity** in any colour component, segment bound or dimension: they raise `out_of_range`, never propagate into output. Tests: Task 5 (colours), Task 7 (segments) and Task 8 (dimensions).
5. **Tiny and degenerate fits**: width 1 with a gradient, a segment, `R~` on a loop of width 1, and `A--B` on width 2 all produce valid output (gaps get zero zones; a width-1 gradient takes the first stop). Tests: Task 9.

---

## File Structure

```
pyproject.toml, LICENSE, README.md, SPEC.md, zensical.toml, .gitignore, .pre-commit-config.yaml
.github/workflows/ci.yml        lint, type-check, tests (3.11–3.14), docs gate
.github/workflows/docs.yml      build doc images, build and deploy the site
.github/workflows/release.yml   release-please PR, then PyPI publish when it merges
release-please-config.json, .release-please-manifest.json
spec/conformance/*.json         language-neutral cases
scripts/build_doc_images.py     renders docs/site/examples/*.yaml to SVG at docs build time
src/led_zone_notation/
  __init__.py      public exports, NOTATION_VERSION
  errors.py        ZoneNotationError, NotationError, ColorError, FitError
  colors/types.py  HSBK, RGB, XY (public); RGBf, Special (private)
  colors/css.py    CSS Color 4 named-color table
  colors/convert.py  kelvin white, HSBK↔RGB, RGB↔XY (HA maths), sRGB→Lab, CIEDE2000
  colors/inputs.py   parse_color(): every input form → working model
  colors/blend.py    blend() for HSBK and RGB, turn_off rule
  dimensions.py    parse_dimensions(), Layout
  pixels.py        row tokenizer and structural checks
  forms.py         request parsing into the Pattern's forms
  fit.py           fitting rows, gradient, segments, colors; seam rules
  pattern.py       Pattern, Cell types, output()
  output.py        Zones, to_dict, JSON
  notation.py      ZoneNotation
  preview/text.py  describe(), Preview
  preview/keys.py  color naming and key assignment
  preview/image.py SVG and PNG rendering
tests/             one test module per src module, plus test_conformance.py and test_properties.py
docs/site/         the documentation site source
```

---

### Task 1: Repository scaffold, CI and docs gate

**Files:**
- Create: `pyproject.toml`, `LICENSE`, `README.md`, `.pre-commit-config.yaml`, `src/led_zone_notation/__init__.py`, `src/led_zone_notation/py.typed`, `tests/test_package.py`, `.github/workflows/ci.yml`
- Modify: `.gitignore`

**Interfaces:**
- Produces: `led_zone_notation.NOTATION_VERSION: Final[str] = "1.0"`; the `uv run pytest`, `uv run ruff check .`, `uv run pyright` commands every later task uses.

- [ ] **Step 1: Check the repository**

The repository already exists, with `origin` at `git@github.com:Djelibeybi/LED-Zone-Notation.git`, and an initial commit holding `.gitignore`, this plan and the design.
Run: `git status -sb && git remote get-url origin`
Expected: `## main...origin/main` (or the branch this work runs on) with nothing uncommitted, and the origin URL above.

- [ ] **Step 2: Write `pyproject.toml`**

Copy the layout of [lifx-async's `pyproject.toml`](https://github.com/Djelibeybi/lifx-async/blob/main/pyproject.toml) with these values: `name = "led-zone-notation"`, `dynamic = ["version"]` with `[tool.hatch.version] path = "src/led_zone_notation/__init__.py"` (a dynamic version keeps `uv.lock` unchanged when release-please bumps it), description "A device-neutral notation for the colors across the zones of LED strips and matrices", `requires-python = ">=3.11"`, `dependencies = []`, `license = "UPL-1.0"`, the same authors, classifiers for 3.11–3.14 plus `Typing :: Typed`, URLs pointing at `https://github.com/Djelibeybi/LED-Zone-Notation` and `https://djelibeybi.github.io/LED-Zone-Notation/`. Dev group (add each with `uv add --dev`, latest versions): `pytest`, `pytest-cov`, `hypothesis`, `ruff`, `pyright`, `prek`, `zensical`, `mkdocstrings-python`. Hatch wheel `packages = ["src/led_zone_notation"]`. Ruff and coverage config as lifx-async. Pyright: `strict = ["src"]`. Pytest: `testpaths = ["tests", "docs/site"]`, `addopts = "--cov=led_zone_notation --cov-report=term-missing --doctest-glob='*.md'"`, coverage `fail_under = 100`. Release config is added in Task 14.

- [ ] **Step 3: Write the failing package test**

```python
# tests/test_package.py
import led_zone_notation

def test_notation_version() -> None:
    assert led_zone_notation.NOTATION_VERSION == "1.0"
```

- [ ] **Step 4: Run it to see it fail**

Run: `uv sync && uv run pytest tests/test_package.py -v`
Expected: FAIL with `AttributeError: module 'led_zone_notation' has no attribute 'NOTATION_VERSION'`

- [ ] **Step 5: Add `NOTATION_VERSION` and `__version__ = "0.0.0"  # x-release-please-version` to `src/led_zone_notation/__init__.py`, and create an empty `py.typed`**

- [ ] **Step 6: Run the test, lint and type-check**

Run: `uv run pytest tests/test_package.py -v && uv run ruff check . && uv run ruff format --check . && uv run pyright`
Expected: PASS, no lint or type errors.

- [ ] **Step 7: Write `README.md`, `.pre-commit-config.yaml` and `ci.yml`, and extend `.gitignore`**

- `README.md`: one-paragraph intent (the musical-score framing from the spec), a 6-line example (Step 1 of Task 10's docs example can replace it later), links to the docs and `SPEC.md`, and credits: keezppc/hass-lifx-mirror (MIT) for `colors`, `gradient` and `segments`, and XPM for the text picture.
- `.gitignore`: it already covers the Python defaults, `.superpowers/` and `site/`. Add `.scratch/` and `docs/site/examples/*.svg`.
- `.pre-commit-config.yaml`: ruff format, ruff check, pyright, as lifx-async.
- `ci.yml`: jobs `lint` (ruff format check, ruff check, pyright), `test` (matrix 3.11, 3.12, 3.13, 3.14; `uv sync --frozen`; `uv run pytest`), and `docs-gate` on `pull_request` only:

```yaml
docs-gate:
  if: github.event_name == 'pull_request' && !contains(github.event.pull_request.labels.*.name, 'no-docs')
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@<pin as lifx-async>
      with: { fetch-depth: 0 }
    - name: Require docs with source changes
      run: |
        changed=$(git diff --name-only "origin/${{ github.base_ref }}...HEAD")
        if echo "$changed" | grep -q '^src/' && ! echo "$changed" | grep -qE '^(docs/site/|SPEC\.md)'; then
          echo "::error::This PR changes src/ without touching docs/site/ or SPEC.md. Add docs or the no-docs label."
          exit 1
        fi
```

- [ ] **Step 8: Commit**

```bash
git add -A && git commit -s -m "build: scaffold led-zone-notation package, CI and docs gate"
```

---

### Task 2: `SPEC.md`, conformance format and the docs site skeleton

The spec is written before any code (design: "Documentation first").

**Files:**
- Create: `SPEC.md`, `spec/conformance/README.md`, `spec/conformance/pixels.json`, `spec/conformance/forms.json`, `spec/conformance/errors.json`, `tests/test_conformance_files.py`, `zensical.toml`, `docs/site/index.md`, `docs/site/spec.md`, `docs/site/changelog.md`, `.github/workflows/docs.yml`

**Interfaces:**
- Produces: the conformance case schema, used by `tests/test_conformance.py` in Task 10:

```json
{
  "name": "stretch-proportional",
  "description": "A--B----C shares 13 leftover zones 4:9 by largest remainder",
  "input": {
    "data": {"pixels": ["A--B----C"], "palette": {"A": "#ff0000", "B": "#00ff00", "C": "#0000ff"}},
    "color_type": "rgb", "options": {}, "dimensions": "16x1", "layout": "linear", "output_color_type": "rgb"
  },
  "expect": {"rows": [[[255,0,0], "…16 entries in to_dict form…"]]}
}
```

  `expect` is either `{"rows": …}` (the `rows` of `Zones.to_dict()`) or `{"error": {"code", "field", "row", "column"}}` (row and column may be `null`). A file is `{"notation_version": "1.0", "cases": [ … ]}`.

- [ ] **Step 1: Write the failing structure test**

```python
# tests/test_conformance_files.py
import json, pathlib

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
            assert set(case["input"]) == {"data", "color_type", "options", "dimensions", "layout", "output_color_type"}
            assert set(case["expect"]) in ({"rows"}, {"error"})
```

- [ ] **Step 2: Run it to see it fail**

Run: `uv run pytest tests/test_conformance_files.py -v`
Expected: FAIL (`assert files`, since the directory is empty).

- [ ] **Step 3: Write `SPEC.md`**

Language-neutral, US English, titled "LED Zone Notation 1.0-draft". Sections, all taken from the design doc's "The notation", "Loops", "Colour input forms", "Colour models" and "Errors" sections, stated as rules rather than decisions:
1. Terms (zone, row, dimensions `WxH`, layout `linear`/`loop`, working model).
2. Request forms and the top-level fields: `pixels`, `palette`, `colors`, `gradient`, `segments`, `notation_version`. Any other field is `unknown_field`.
3. `pixels`: tokens, reserved characters `- ~ / * ?` and space, keys as one code point, and each operator's rule.
4. Fitting: integer largest remainder (algorithm in Task 8 Step 3), ties to the leftmost gap, zero-zone gaps, blend positions `j/(n+1)`.
5. Loops: the seam gap (Task 9 Step 3), loop gradient `i/W`, wrapping segments.
6. `colors`, `gradient` (`i/(W−1)`; width 1 takes the first stop), `segments` (midpoint `(i+0.5)/W×100`, `start ≤ p < end`, later wins, outside is `turn_off`; a segment is `{start, end, color}` or `{start, end, <inline color dict keys>}`, the keezppc shape).
7. Colour input forms with units and defaults, exactly as Task 5 and Task 6 implement them.
8. Models, blending, conversions, with every constant: the Kim et al. Planckian coefficients, the sRGB↔XYZ matrices, HA's Wide RGB D65 matrices and gamma, D65 white `(0.3127, 0.3290)`, the CIELAB white `(0.95047, 1.0, 1.08883)`, CIEDE2000 per Sharma et al. 2005, and round-half-to-even for integer outputs.
9. Versioning (absent means 1.0; another major is `unsupported_notation_version`; a newer minor is accepted).
10. Errors: the code table from Task 3 with each code's field and placeholders.
11. Conformance: the case schema above and the tolerances in Global Constraints.

- [ ] **Step 4: Write the seed conformance cases**

`spec/conformance/pixels.json` (all `rgb` working and output, palette `A`/`B`/`C` = `#ff0000`/`#00ff00`/`#0000ff`, linear):
- `stretch-proportional`: `A--B----C` on `16x1` gives A×5, B×10, C×1.
- `stretch-tie-leftmost`: `A-B-C` on `4x1` gives A, A, B, C.
- `fixed-width`: `A//B//` on `4x1` gives A, A, B, B.
- `star-repeat`: `A//B//*` on `7x1` gives A, A, B, B, A, A, B.
- `zero-zone-gap`: `A--B` on `2x1` gives A, B.
- `keep`: `?--A` on `4x1` gives null, null, null, A.

`spec/conformance/errors.json`:
- `row-too-short`: `A//B//` on `5x1` gives `FitError` `row_too_short`, field `pixels`, row 0, column `null`.
- `row-too-long`: `ABC` on `2x1` gives `row_too_long`, row 0.
- `unknown-key`: `AXB` gives `unknown_palette_key`, row 0, column 1.
- `two-forms`: `{"colors": […], "gradient": […]}` gives `multiple_forms`, field `null`.

`spec/conformance/forms.json`: the gradient and segment examples from Task 9 Step 1, in `hsbk` working and output.

`spec/conformance/README.md`: how another reader runs the cases, and the tolerances.

- [ ] **Step 5: Run the structure test**

Run: `uv run pytest tests/test_conformance_files.py -v`
Expected: PASS.

- [ ] **Step 6: Docs site skeleton**

`zensical.toml` as lifx-async's, with `docs_dir = "docs/site"`, `site_name = "LED Zone Notation"`, and nav: Home, Tutorial, Notation (Forms, Operators, Fitting, Loops), Colors (Input forms, Models and conversions), Previews, Errors, API reference, Specification, Changelog. `docs/site/spec.md` includes `SPEC.md` with a snippet include. `docs/site/changelog.md` holds only `# Changelog`, because release-please adds each release below that heading. `index.md` holds the intent, a "Who is this for" section and install instructions. Each other nav page starts as a heading plus one sentence saying what it will cover, and the tasks below fill them. `docs.yml`: on push to `main`, `uv sync --frozen`, `uv run scripts/build_doc_images.py` (added in Task 13; until then the step is guarded with `if [ -f scripts/build_doc_images.py ]`), `uv run zensical build`, then deploy to GitHub Pages as lifx-async does.

Run: `uv run zensical build`
Expected: the site builds with no warnings.

- [ ] **Step 7: Commit**

```bash
git add -A && git commit -s -m "docs: add LED Zone Notation 1.0-draft spec, conformance format and docs site"
```

---

### Task 3: Errors

**Files:**
- Create: `src/led_zone_notation/errors.py`, `tests/test_errors.py`, `docs/site/errors.md`
- Modify: `src/led_zone_notation/__init__.py` (export the four classes)

**Interfaces:**
- Produces:

```python
class ZoneNotationError(ValueError):
    code: str; field: str | None; row: int | None; column: int | None
    key: str | None; placeholders: dict[str, str]
    def __init__(self, code: str, message: str, *, field: str | None = None, row: int | None = None,
                 column: int | None = None, key: str | None = None,
                 placeholders: Mapping[str, object] | None = None) -> None
    def with_note(self, note: str) -> Self   # same class, code and attributes; message + " " + note
class NotationError(ZoneNotationError): ...
class ColorError(ZoneNotationError): ...
class FitError(ZoneNotationError): ...
```

  `placeholders` values are stored as `str(value)`. `str(err)` is the message. The codes used across the plan:
  - NotationError: `invalid_request`, `no_form`, `multiple_forms`, `unknown_field`, `pixels_without_palette`, `palette_without_pixels`, `invalid_notation_version`, `unsupported_notation_version`, `invalid_palette_key`, `unknown_palette_key`, `empty_row`, `slash_needs_letter`, `dash_needs_zone`, `blend_needs_letters`, `blend_beside_keep`, `star_not_last`, `stretch_before_star`, `seam_gap_on_linear`, `nothing_to_repeat`, `empty_gradient`, `keep_in_gradient`, `invalid_segment`, `invalid_dimensions`;
  - ColorError: `invalid_color`, `unknown_color`, `ambiguous_color`, `out_of_range`, `conflicting_brightness`;
  - FitError: `row_count_mismatch`, `row_too_long`, `row_too_short`, `wrong_color_count`.

- [ ] **Step 1: Write the failing tests**

```python
def test_attributes_and_placeholders_are_strings() -> None:
    err = FitError("row_too_long", "Row 2 needs 30 zones but has 25.", field="pixels", row=2,
                   placeholders={"row": 2, "needed": 30, "width": 25})
    assert isinstance(err, ZoneNotationError) and isinstance(err, ValueError)
    assert (err.code, err.field, err.row, err.column, err.key) == ("row_too_long", "pixels", 2, None, None)
    assert err.placeholders == {"row": "2", "needed": "30", "width": "25"}
    assert str(err) == "Row 2 needs 30 zones but has 25."

def test_with_note_keeps_everything_but_the_message() -> None:
    err = NotationError("unknown_field", "Unknown field 'sparkle'.", key="sparkle")
    noted = err.with_note("This pattern declares notation 1.3; this reader supports 1.0.")
    assert type(noted) is NotationError and noted.code == "unknown_field" and noted.key == "sparkle"
    assert str(noted) == "Unknown field 'sparkle'. This pattern declares notation 1.3; this reader supports 1.0."
```

- [ ] **Step 2: Run to see it fail**

Run: `uv run pytest tests/test_errors.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Implement `errors.py` and export the four classes from `__init__.py`**

- [ ] **Step 4: Run tests, lint and type-check**

Run: `uv run pytest tests/test_errors.py -v && uv run ruff check . && uv run pyright`
Expected: PASS.

- [ ] **Step 5: Write `docs/site/errors.md`**

Cover the class hierarchy, the attributes, the full code table (code, class, field, placeholders, an example message), the "first error wins" order, the newer-minor note, and a section "Using errors in Home Assistant" showing `ServiceValidationError(translation_domain=..., translation_key=err.code, translation_placeholders=err.placeholders)`.

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -s -m "feat: add error types with stable codes and placeholders"
```

---

### Task 4: Color types and conversions

**Files:**
- Create: `src/led_zone_notation/colors/__init__.py`, `colors/types.py`, `colors/convert.py`, `tests/test_convert.py`
- Modify: `src/led_zone_notation/__init__.py` (export `HSBK`, `RGB`, `XY`)

**Interfaces:**
- Produces (`colors/types.py`, every class `@dataclass(frozen=True, slots=True)`):
  - `HSBK(hue: float, saturation: float, brightness: float, kelvin: int)`: hue 0–360, saturation and brightness 0–100. `to_dict() -> dict[str, float | int]` with keys `hue`, `saturation`, `brightness`, `kelvin`.
  - `RGB(red: int, green: int, blue: int)`: `to_list() -> list[int]`, `to_hex() -> str` (`"#rrggbb"`).
  - `XY(x: float, y: float, brightness: float)`: `to_dict()`.
  - Private `RGBf(red: float, green: float, blue: float)` on 0–255, used as the RGB working value.
  - `class Special(enum.Enum): TURN_OFF = "turn_off"; USE_CURRENT = "use_current"`.
  - `WorkingColor = HSBK | RGBf`.
- Produces (`colors/convert.py`):
  - `kelvin_white(kelvin: int, rgb_white_kelvin: int) -> tuple[float, float, float]`: encoded 0–1 per channel, largest channel 1.0, exactly `(1.0, 1.0, 1.0)` when `kelvin == rgb_white_kelvin`.
  - `hsbk_to_rgbf(c: HSBK, rgb_white_kelvin: int) -> RGBf`
  - `rgbf_to_hsbk(c: RGBf, rgb_white_kelvin: int) -> HSBK`
  - `rgbf_to_rgb(c: RGBf) -> RGB` (round half to even)
  - `xy_to_rgbf(x: float, y: float) -> RGBf`: HA's `color_xy_to_RGB` maths at brightness 255, unrounded and untruncated.
  - `rgbf_to_xy(c: RGBf) -> XY`: HA's `color_RGB_to_xy_brightness` matrix for x and y, unrounded; brightness = max channel / 255 × 100; black gives `XY(0.3127, 0.3290, 0.0)`.
  - `rgbf_to_lab(c: RGBf) -> tuple[float, float, float]` (sRGB D65)
  - `delta_e_2000(lab1, lab2) -> float`
  - `to_lab(c: WorkingColor, rgb_white_kelvin: int) -> tuple[float, float, float]`

- [ ] **Step 1: Write the failing tests**

```python
W = 6500
def test_kelvin_white_neutral_and_warm() -> None:
    assert kelvin_white(6500, W) == (1.0, 1.0, 1.0)
    r, g, b = kelvin_white(2700, W)
    assert r == 1.0 and 0 < b < g < 1.0
    assert kelvin_white(4000, W)[2] > kelvin_white(2700, W)[2]   # cooler means bluer
    assert max(kelvin_white(10000, W)) == 1.0 and max(kelvin_white(1000, W)) == 1.0

def test_hsbk_to_rgb_is_hsv_for_saturated_colors() -> None:
    assert rgbf_to_rgb(hsbk_to_rgbf(HSBK(0, 100, 100, 3500), W)) == RGB(255, 0, 0)
    assert rgbf_to_rgb(hsbk_to_rgbf(HSBK(240, 100, 50, 3500), W)) == RGB(0, 0, 128)  # 127.5 rounds half-even
    assert rgbf_to_rgb(hsbk_to_rgbf(HSBK(0, 0, 100, 6500), W)) == RGB(255, 255, 255)

def test_rgb_to_hsbk_uses_rgb_white_kelvin() -> None:
    assert rgbf_to_hsbk(RGBf(255, 0, 0), W) == HSBK(0.0, 100.0, 100.0, 6500)
    assert rgbf_to_hsbk(RGBf(255, 255, 255), W) == HSBK(0.0, 0.0, 100.0, 6500)

def test_xy_matches_home_assistant_at_full_brightness() -> None:
    for xy, expected in [((0.35, 0.35), (255, 243, 222)), ((1, 0), (255, 0, 60)),
                         ((0, 1), (0, 255, 0)), ((0, 0), (0, 63, 255))]:
        got = xy_to_rgbf(*xy)
        assert all(abs(a - b) <= 1 for a, b in zip((got.red, got.green, got.blue), expected))

def test_rgb_to_xy() -> None:
    red = rgbf_to_xy(RGBf(255, 0, 0))
    assert abs(red.x - 0.701) < 0.0005 and abs(red.y - 0.299) < 0.0005 and red.brightness == 100.0
    assert rgbf_to_xy(RGBf(0, 0, 0)) == XY(0.3127, 0.3290, 0.0)
    assert rgbf_to_xy(RGBf(128, 0, 0)).brightness == pytest.approx(128 / 255 * 100)

def test_lab_and_ciede2000_reference_values() -> None:
    assert rgbf_to_lab(RGBf(255, 0, 0)) == pytest.approx((53.2408, 80.0925, 67.2032), abs=0.01)
    assert delta_e_2000((50.0, 2.6772, -79.7751), (50.0, 0.0, -82.7485)) == pytest.approx(2.0425, abs=1e-4)
    assert delta_e_2000((50.0, 2.5, 0.0), (73.0, 25.0, -18.0)) == pytest.approx(27.1492, abs=1e-4)
```

- [ ] **Step 2: Run to see it fail**

Run: `uv run pytest tests/test_convert.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Implement `types.py` and `convert.py`**

`kelvin_white`: Kim et al. 2002 Planckian xy. x uses the 1667–4000 coefficients `(-0.2661239e9, -0.2343589e6, 0.8776956e3, 0.179910)` below 4000 K and `(-3.0258469e9, 2.1070379e6, 0.2226347e3, 0.240390)` from 4000 K. y uses `(-1.1063814, -1.34811020, 2.18555832, -0.20219683)` below 2222 K (extended down to 1000 K), `(-0.9549476, -1.37418593, 2.09137015, -0.16748867)` for 2222–4000 K, and `(3.0817580, -5.87338670, 3.75112997, -0.37001483)` from 4000 K. Then xy → XYZ with Y = 1 → linear sRGB (matrix in `SPEC.md`), clip negatives to 0, sRGB-encode, and divide per channel by the same result for `rgb_white_kelvin`. Finally divide by the largest channel. `hsbk_to_rgbf`: `255 × B/100 × ((1 − S/100) × W(K) + S/100 × hsv(h, 1, 1))`. `rgbf_to_hsbk`: `colorsys.rgb_to_hsv` on values / 255, scaled to degrees and percent. The xy functions copy HA's arithmetic from `homeassistant/util/color.py` (`color_xy_brightness_to_RGB` with brightness 255, and `color_RGB_to_xy_brightness`), without its rounding.

- [ ] **Step 4: Run tests, lint and type-check**

Run: `uv run pytest tests/test_convert.py -v && uv run pyright`
Expected: PASS.

- [ ] **Step 5: Docs and spec constants**

Write `docs/site/colors/models.md`: the working-model idea, the HSBK and RGB formulas, kelvin whites, CIE output, the cross-model round-trip limits and the model options with their defaults (`rgb_white_kelvin` 6500, `white_kelvin` 4000, `cold_white_kelvin` 6500, `warm_white_kelvin` 2700). Check that every constant used in Step 3 appears verbatim in `SPEC.md` section 8.

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -s -m "feat: add color types and conversions between HSBK, RGB, XY and CIELAB"
```

---

### Task 5: Color input parsing

**Files:**
- Create: `src/led_zone_notation/colors/css.py`, `colors/inputs.py`, `tests/test_inputs.py`, `docs/site/colors/inputs.md`

**Interfaces:**
- Consumes: Task 4's types and conversions; Task 3's `ColorError`.
- Produces:

```python
@dataclass(frozen=True, slots=True)
class ColorOptions:
    rgb_white_kelvin: int = 6500
    white_kelvin: int = 4000
    cold_white_kelvin: int = 6500
    warm_white_kelvin: int = 2700

def parse_color(value: object, *, working: Literal["hsbk", "rgb"], options: ColorOptions,
                field: str, key: str | None = None, index: int | None = None) -> WorkingColor | Special
```

  `field`, `key` and `index` go into any `ColorError` raised: `key` for palette entries, and `index` as the error's `column` for `colors`, `gradient` and `segments` entries.

Recognition rules (these also go into `SPEC.md` section 7):
- `str`: `"turn_off"` and `"use_current"` map to `Special`. Hex is `#rgb` or `#rrggbb`, case-insensitive; any other length is `invalid_color`. `rgb(r g b)` or `rgb(r, g, b)` takes integers 0–255. `hsl(h s% l%)` with or without commas. A CSS Color 4 name is case-insensitive. Anything else is `unknown_color`.
- `list` or `tuple`: length 3, 4 or 5 of ints 0–255 is RGB, RGBW or RGBWW. Any other length is `ambiguous_color`.
- `dict`: the key set must fit exactly one form, or it's `ambiguous_color` (keys from two forms) or `invalid_color` (unknown keys):
  - HSBK: subset of `{hue, saturation, brightness, kelvin}`; defaults 0, 0, 100, 3500.
  - HSV: `{hue, saturation, value}`.
  - RGB family: `{red, green, blue}`, optionally with `white`, or with both `cold_white` and `warm_white`.
  - CIE: `{x, y}`, optionally with `brightness`.
  - White: `{kelvin}` or `{mireds}`, optionally with `brightness`. `{kelvin}` alone, or with `brightness`, is a subset of HSBK, so it counts as HSBK, and an HSBK with saturation 0 is the same white.
  - HA: at least one of `rgb_color`, `rgbw_color`, `rgbww_color`, `hs_color`, `xy_color`, `color_temp_kelvin`, `color_name`, with optional `brightness` (0–255) or `brightness_pct`. More than one colour key is `ambiguous_color`, except `hs_color` plus `color_temp_kelvin`. Both brightness keys together are `conflicting_brightness`.
- Numbers must be `int` or `float`, not `bool` and not strings. Kelvin must be a whole number from 1000 to 10000 (`3500.0` is accepted). NaN, infinity or anything out of range is `out_of_range`, with placeholders `component`, `value`, `min` and `max`.
- Native results: HSBK, HSV, white and `hs_color` forms are HSBK-native. HSV, which is an RGB-space model, gets kelvin = `rgb_white_kelvin`; `hs_color` gets `color_temp_kelvin` or 3500. Everything else is RGB-native. RGBW and RGBWW add `kelvin_white(channel kelvin) × value` per white channel; if the sum goes over 255, every channel is scaled down by the same factor. xy uses `xy_to_rgbf` at full brightness, then scales by brightness. HA's `brightness` or `brightness_pct` scales RGB-native colours and sets B for HSBK-native ones.
- Converted to the working model with Task 4's functions. HSBK-native into an HSBK working model is untouched.

- [ ] **Step 1: Write the failing tests**

```python
O = ColorOptions()
def p(v, working="rgb"): return parse_color(v, working=working, options=O, field="palette", key="A")

def test_strings() -> None:
    assert p("#f80") == RGBf(255, 136, 0)
    assert p("#FF8000") == RGBf(255, 128, 0)
    assert p("rebeccapurple") == RGBf(102, 51, 153)
    assert p("rgb(255 128 0)") == p("rgb(255, 128, 0)") == RGBf(255, 128, 0)
    assert rgbf_to_rgb(p("hsl(30 100% 50%)")) == RGB(255, 128, 0)
    assert p("turn_off") is Special.TURN_OFF and p("use_current") is Special.USE_CURRENT

def test_hsbk_dict_defaults_and_passthrough() -> None:
    assert p({"hue": 120}, "hsbk") == HSBK(120, 0, 100, 3500)
    assert p({"hue": 30, "saturation": 100, "brightness": 60, "kelvin": 3500}, "hsbk") == HSBK(30, 100, 60, 3500)
    assert p({"kelvin": 2700, "brightness": 50}, "hsbk") == HSBK(0, 0, 50, 2700)
    assert p({"mireds": 370}, "hsbk") == HSBK(0, 0, 100, 2703)   # round(1e6 / 370)

def test_lists_and_rgb_family() -> None:
    assert p([255, 0, 0], "hsbk") == HSBK(0.0, 100.0, 100.0, 6500)
    assert p({"red": 0, "green": 0, "blue": 0, "white": 255}) == RGBf(*(255 * c for c in kelvin_white(4000, 6500)))

def test_home_assistant_keys() -> None:
    assert p({"rgb_color": [255, 0, 0], "brightness": 128}) == RGBf(128, 0, 0)
    assert p({"hs_color": [240, 100], "color_temp_kelvin": 2700, "brightness_pct": 50}, "hsbk") == HSBK(240, 100, 50, 2700)
    assert p({"color_name": "red"}) == RGBf(255, 0, 0)

@pytest.mark.parametrize(("value", "code"), [
    ("#ff8000c0", "invalid_color"), ("sparkly", "unknown_color"), ([0.3, 0.6], "ambiguous_color"),
    ({"hue": 1, "red": 2}, "ambiguous_color"), ({"glow": 1}, "invalid_color"),
    ({"hue": 361}, "out_of_range"), ({"hue": float("nan")}, "out_of_range"), ({"saturation": float("inf")}, "out_of_range"),
    ({"hue": "120"}, "invalid_color"), ({"hue": True}, "invalid_color"), ({"saturation": None}, "invalid_color"),
    ({"kelvin": 3500.5}, "invalid_color"), ({"kelvin": 999}, "out_of_range"), ([256, 0, 0], "out_of_range"),
    ({"rgb_color": [1, 2, 3], "brightness": 1, "brightness_pct": 1}, "conflicting_brightness"),
    ({"rgb_color": [1, 2, 3], "xy_color": [0.3, 0.3]}, "ambiguous_color"),
])
def test_errors_name_the_problem(value, code) -> None:
    with pytest.raises(ColorError) as info:
        p(value)
    assert info.value.code == code and info.value.field == "palette" and info.value.key == "A"
```

- [ ] **Step 2: Run to see it fail**

Run: `uv run pytest tests/test_inputs.py -v`
Expected: FAIL with `ImportError`.

- [ ] **Step 3: Implement `css.py`** (the CSS Color 4 named-color table: the 148 names mapped to `(r, g, b)`) **and `parse_color` in `inputs.py`**

- [ ] **Step 4: Run tests, lint and type-check**

Run: `uv run pytest tests/test_inputs.py -v && uv run pyright`
Expected: PASS.

- [ ] **Step 5: Docs, spec and conformance**

Write `docs/site/colors/inputs.md`: one subsection per form with a YAML example, its units and defaults, the special values, the ambiguity rules with why they exist (8-digit hex, two-element lists, a lone `brightness`), and how HA keys behave. Update `SPEC.md` section 7 to match. Add `spec/conformance/colors.json`, with one case per form and per error code from Step 1, using a one-zone `colors` request on `1x1`.

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -s -m "feat: parse every supported color input form"
```

---

### Task 6: Blending

**Files:**
- Create: `src/led_zone_notation/colors/blend.py`, `tests/test_blend.py`

**Interfaces:**
- Consumes: `HSBK`, `RGBf`, `Special` (Task 4).
- Produces: `blend(a: WorkingColor | Special, b: WorkingColor | Special, t: Fraction) -> WorkingColor | Special`. `Special.USE_CURRENT` is never passed in (the parser rejects it first). `Special.TURN_OFF` is returned only when both ends are `TURN_OFF`.

Rules (`SPEC.md` section 8):
- HSBK follows the reference `_interpolate`. A saturation-0 end takes the other end's hue; hue moves by `((end − start + 180) mod 360) − 180`; saturation and brightness are linear; kelvin is linear, then `round()` (half-even).
- `TURN_OFF` against an HSBK colour X gives `HSBK(X.hue, X.saturation, X.brightness × (1 − t), X.kelvin)` when TURN_OFF is the end, and the mirror image when it's the start.
- RGB is linear per channel; `TURN_OFF` is `RGBf(0, 0, 0)`.
- Compute in `Fraction` and convert to `float` only for the final component values.

- [ ] **Step 1: Write the failing tests**

```python
H = Fraction(1, 2)
def test_hsbk_reference_behavior() -> None:
    assert blend(HSBK(350, 100, 100, 3500), HSBK(10, 100, 100, 3500), H).hue == 0
    assert blend(HSBK(240, 100, 100, 3500), HSBK(0, 0, 100, 6500), H) == HSBK(240, 50, 100, 5000)
    assert blend(HSBK(0, 100, 100, 3500), HSBK(0, 100, 100, 3501), H).kelvin == 3500   # half-even

def test_turn_off_only_dims() -> None:
    assert blend(HSBK(0, 100, 100, 3500), Special.TURN_OFF, H) == HSBK(0, 100, 50, 3500)
    assert blend(Special.TURN_OFF, HSBK(120, 80, 60, 2700), Fraction(1, 4)) == HSBK(120, 80, 15, 2700)
    assert blend(Special.TURN_OFF, Special.TURN_OFF, H) is Special.TURN_OFF

def test_explicit_dark_end_blends_normally() -> None:
    assert blend(HSBK(0, 100, 100, 3500), HSBK(240, 100, 0, 3500), H) == HSBK(300, 100, 50, 3500)

def test_rgb_linear() -> None:
    assert blend(RGBf(255, 0, 0), RGBf(0, 0, 255), H) == RGBf(127.5, 0, 127.5)
    assert blend(RGBf(200, 100, 0), Special.TURN_OFF, Fraction(1, 4)) == RGBf(150, 75, 0)
```

- [ ] **Step 2: Run to see it fail**, with `uv run pytest tests/test_blend.py -v`. Expected: `ImportError`.
- [ ] **Step 3: Implement `blend`.**
- [ ] **Step 4: Run tests and pyright.** Expected: PASS.
- [ ] **Step 5: Docs.** Add a "Blending" section to `docs/site/colors/models.md` with the `turn_off` rule and the explicit-dark-colour example, and make `SPEC.md` section 8 match.
- [ ] **Step 6: Commit** with `git commit -s -m "feat: blend colors in the working model"`.

---

### Task 7: Requests, `pixels` rows and `ZoneNotation.parse`

**Files:**
- Create: `src/led_zone_notation/pixels.py`, `forms.py`, `pattern.py` (types only in this task), `notation.py`, `tests/test_parse.py`, `docs/site/notation/forms.md`, `docs/site/notation/operators.md`
- Modify: `__init__.py` (export `ZoneNotation`, `Pattern`)

**Interfaces:**
- Consumes: `parse_color`, `ColorOptions` (Task 5); errors (Task 3).
- Produces:
  - `pixels.py`:

```python
@dataclass(frozen=True, slots=True)
class Letter: color: WorkingColor | Special; width: int | None; column: int   # width None = plain letter
@dataclass(frozen=True, slots=True)
class Keep: column: int
@dataclass(frozen=True, slots=True)
class Gap: kind: Literal["-", "~"]; count: int; column: int
@dataclass(frozen=True, slots=True)
class Star: column: int
Token = Letter | Keep | Gap | Star
def tokenize_row(row: str, palette: Mapping[str, WorkingColor | Special], *, row_index: int) -> tuple[Token, ...]
```

  `tokenize_row` makes all the checks that don't depend on layout:
  - an empty row is `empty_row`;
  - a character that isn't a palette key or an operator is `unknown_palette_key`, with `key` and `column` set;
  - `/` must follow a letter or `/` (`slash_needs_letter`);
  - `-` must follow a letter, a slash run or `?`, and a leading `-` is deferred to fitting (`dash_needs_zone` if it follows `~` or `*`);
  - `~` must not touch `?` or a `use_current` key (`blend_beside_keep`);
  - a `~` with a letter on neither side and not at a row edge is `blend_needs_letters`;
  - `*` must be last (`star_not_last`), and no gap may come before it (`stretch_before_star`).

  A palette key resolving to `Special.USE_CURRENT` becomes `Keep`.
  - `forms.py` / `pattern.py`:

```python
@dataclass(frozen=True, slots=True)
class PixelsForm: rows: tuple[tuple[Token, ...], ...]
@dataclass(frozen=True, slots=True)
class ColorsForm: colors: tuple[WorkingColor | Special, ...]   # USE_CURRENT allowed here
@dataclass(frozen=True, slots=True)
class GradientForm: stops: tuple[WorkingColor | Special, ...]   # no USE_CURRENT
@dataclass(frozen=True, slots=True)
class Segment: start: Fraction; end: Fraction; color: WorkingColor | Special; index: int
@dataclass(frozen=True, slots=True)
class SegmentsForm: segments: tuple[Segment, ...]
Form = PixelsForm | ColorsForm | GradientForm | SegmentsForm

@dataclass(frozen=True, slots=True)
class Pattern:
    form: Form; working: Literal["hsbk", "rgb"]; options: ColorOptions; notation_version: str
```

  - `notation.py`:

```python
class ZoneNotation:
    def __init__(self, color_type: Literal["hsbk", "rgb"] = "hsbk", *, rgb_white_kelvin: int = 6500,
                 white_kelvin: int = 4000, cold_white_kelvin: int = 6500, warm_white_kelvin: int = 2700) -> None
    color_type: str; options: ColorOptions
    def parse(self, data: Mapping[str, object]) -> Pattern
```

  A bad `color_type` or option is a plain `ValueError` (a programmer error). `parse` checks, in order:
  1. a non-mapping is `invalid_request`;
  2. an unknown top-level field is `unknown_field`, with `key`;
  3. `notation_version` must match `^\d+\.\d+$` (`invalid_notation_version`), and a different major is `unsupported_notation_version`, with placeholders `declared` and `supported`;
  4. no form is `no_form`, and more than one is `multiple_forms`; `pixels` without `palette` and the reverse have their own codes;
  5. palette keys must be one code point and not reserved (`invalid_palette_key`); each value is parsed in key order;
  6. rows are tokenized in order;
  7. for `colors`, entries are parsed;
  8. for `gradient`, at least one stop (`empty_gradient`), with `use_current` rejected (`keep_in_gradient`);
  9. for `segments`, each one needs numeric `start` and `end` from 0 to 100 and `start != end` (`invalid_segment`, `column` = segment index), plus a colour given as `color` or as inline colour keys. `start > end` is accepted here and checked against the layout at output.

  If a `ZoneNotationError` is raised while the declared minor version is above 0, `parse` re-raises `err.with_note(f"This pattern declares notation {declared}; this reader supports {NOTATION_VERSION}.")`.

- [ ] **Step 1: Write the failing tests**

```python
zn = ZoneNotation("rgb")
PAL = {"A": "#ff0000", "B": "#0000ff"}

def test_parses_each_form() -> None:
    assert isinstance(zn.parse({"pixels": ["A-B"], "palette": PAL}).form, PixelsForm)
    assert isinstance(zn.parse({"colors": ["#ff0000"]}).form, ColorsForm)
    assert isinstance(zn.parse({"gradient": ["red", "blue"]}).form, GradientForm)
    seg = zn.parse({"segments": [{"start": 0, "end": 50, "hue": 30}, {"start": 50, "end": 100, "color": "blue"}]})
    assert [s.start for s in seg.form.segments] == [Fraction(0), Fraction(50)]

def test_tokens() -> None:
    a, b = RGBf(255, 0, 0), RGBf(0, 0, 255)
    form = zn.parse({"pixels": ["A//B--?", "~A~~B"], "palette": PAL}).form
    assert form.rows[0] == (Letter(a, 2, 0), Letter(b, None, 3), Gap("-", 2, 4), Keep(6))
    assert form.rows[1] == (Gap("~", 1, 0), Letter(a, None, 1), Gap("~", 2, 2), Letter(b, None, 4))

@pytest.mark.parametrize(("data", "code", "row", "column"), [
    ([], "invalid_request", None, None), ({}, "no_form", None, None),
    ({"colors": [], "gradient": []}, "multiple_forms", None, None),
    ({"pixels": ["A"]}, "pixels_without_palette", None, None),
    ({"pixels": ["A"], "palette": PAL, "sparkle": 1}, "unknown_field", None, None),
    ({"pixels": ["A"], "palette": PAL, "notation_version": "2.0"}, "unsupported_notation_version", None, None),
    ({"pixels": ["A"], "palette": PAL, "notation_version": "v1"}, "invalid_notation_version", None, None),
    ({"pixels": ["A"], "palette": {"-": "red"}}, "invalid_palette_key", None, None),
    ({"pixels": ["A"], "palette": {"🎃️": "orange"}}, "invalid_palette_key", None, None),
    ({"pixels": ["A🎃️"], "palette": {**PAL, "🎃": "orange"}}, "unknown_palette_key", 0, 2),
    ({"pixels": ["AXB"], "palette": PAL}, "unknown_palette_key", 0, 1),
    ({"pixels": [""], "palette": PAL}, "empty_row", 0, None),
    ({"pixels": ["?/"], "palette": PAL}, "slash_needs_letter", 0, 1),
    ({"pixels": ["A~-B"], "palette": PAL}, "dash_needs_zone", 0, 2),
    ({"pixels": ["A~?"], "palette": PAL}, "blend_beside_keep", 0, 1),
    ({"pixels": ["A*B"], "palette": PAL}, "star_not_last", 0, 1),
    ({"pixels": ["A-B*"], "palette": PAL}, "stretch_before_star", 0, 3),
    ({"gradient": []}, "empty_gradient", None, None),
    ({"gradient": ["red", "use_current"]}, "keep_in_gradient", None, 1),
    ({"segments": [{"start": 10, "end": 10, "color": "red"}]}, "invalid_segment", None, 0),
    ({"segments": [{"start": -1, "end": 10, "color": "red"}]}, "invalid_segment", None, 0),
    ({"segments": [{"start": float("nan"), "end": 10, "color": "red"}]}, "invalid_segment", None, 0),
])
def test_structural_errors(data, code, row, column) -> None:
    with pytest.raises(ZoneNotationError) as info:
        zn.parse(data)
    assert (info.value.code, info.value.row, info.value.column) == (code, row, column)

def test_newer_minor_is_accepted_and_noted() -> None:
    assert zn.parse({"pixels": ["A"], "palette": PAL, "notation_version": "1.4"}).notation_version == "1.4"
    with pytest.raises(NotationError, match="declares notation 1.4; this reader supports 1.0"):
        zn.parse({"pixels": ["A"], "palette": PAL, "notation_version": "1.4", "sparkle": 1})

def test_default_version_and_palette_conversion() -> None:
    pat = ZoneNotation("hsbk").parse({"pixels": ["A"], "palette": {"A": [255, 0, 0]}})
    assert pat.notation_version == "1.0"
    assert pat.form.rows[0][0].color == HSBK(0.0, 100.0, 100.0, 6500)
```

  The second row is valid at parse time because its leading `~` is deferred to fitting. A letter's width is its number of `/` characters (`A//` is width 2).

- [ ] **Step 2: Run to see it fail.** Expected: `ImportError`.
- [ ] **Step 3: Implement `pixels.py`, `forms.py`, the `pattern.py` types and `notation.py`.**
- [ ] **Step 4: Run tests and pyright.** Expected: PASS.
- [ ] **Step 5: Docs.** Write `docs/site/notation/forms.md` (the four forms, `notation_version`, the segment shapes) and `docs/site/notation/operators.md` (one section per operator, with a YAML example and its error codes). Add each Step 1 error case to `spec/conformance/errors.json`.
- [ ] **Step 6: Commit** with `git commit -s -m "feat: parse requests and pixels rows into patterns"`.

---

### Task 8: Dimensions and fitting `pixels` on linear rows

**Files:**
- Create: `src/led_zone_notation/dimensions.py`, `fit.py`, `tests/test_fit_pixels.py`, `docs/site/tutorial.md`, `docs/site/notation/fitting.md`

**Interfaces:**
- Produces:

```python
Layout = Literal["linear", "loop"]
def parse_dimensions(value: str | tuple[int, int]) -> tuple[int, int]   # NotationError invalid_dimensions, field "dimensions"

@dataclass(frozen=True, slots=True)
class Blend: start: WorkingColor | Special; end: WorkingColor | Special; t: Fraction
Cell = WorkingColor | Special | Blend | None      # None = leave as is; Special here is only TURN_OFF

def fit(pattern: Pattern, width: int, height: int, layout: Layout) -> tuple[tuple[Cell, ...], ...]
def fit_pixels_row(tokens: tuple[Token, ...], width: int, layout: Layout, *, row_index: int) -> tuple[Cell, ...]
def largest_remainder(total: int, weights: Sequence[int]) -> list[int]
```

  `parse_dimensions` accepts `"WxH"` with the separator `x`, `X` or `×`, digits only and no spaces, or a 2-tuple of `int` (not `bool`). Both parts must be ≥ 1. `fit` checks `pixels` row count against `height` (`row_count_mismatch`, with placeholders `expected` and `actual`). In this task it handles `PixelsForm` on `"linear"` only; Task 9 adds the rest.

- [ ] **Step 1: Write the failing tests**

```python
A, B, C = RGBf(255, 0, 0), RGBf(0, 255, 0), RGBf(0, 0, 255)
PAL = {"A": "#ff0000", "B": "#00ff00", "C": "#0000ff"}
def row(s, w): return fit(ZoneNotation("rgb").parse({"pixels": [s], "palette": PAL}), w, 1, "linear")[0]

def test_largest_remainder() -> None:
    assert largest_remainder(13, [2, 4]) == [4, 9]
    assert largest_remainder(1, [1, 1]) == [1, 0]
    assert largest_remainder(0, [3, 1]) == [0, 0]

def test_examples_from_the_spec() -> None:
    assert row("A--B----C", 16) == (A,) * 5 + (B,) * 10 + (C,)
    assert row("A-B-C", 4) == (A, A, B, C)
    assert row("A//B//", 4) == (A, A, B, B)
    assert row("A/B", 2) == (A, B)
    assert row("A//B//*", 7) == (A, A, B, B, A, A, B)
    assert row("A--B", 2) == (A, B)
    assert row("?--A", 4) == (None, None, None, A)

def test_blend_positions() -> None:
    assert row("A~~~C", 5) == (A, Blend(A, C, Fraction(1, 4)), Blend(A, C, Fraction(2, 4)), Blend(A, C, Fraction(3, 4)), C)

@pytest.mark.parametrize(("s", "w", "code"), [("A//B//", 5, "row_too_short"), ("ABC", 2, "row_too_long"),
                                              ("A//B//", 3, "row_too_long"), ("~A", 3, "seam_gap_on_linear"),
                                              ("A~", 3, "seam_gap_on_linear"), ("-A", 3, "seam_gap_on_linear")])
def test_fit_errors(s, w, code) -> None:
    with pytest.raises(ZoneNotationError) as info:
        row(s, w)
    assert info.value.code == code and info.value.row == 0

@pytest.mark.parametrize("value", ["8X8", "8×8"])
def test_dimension_separators(value) -> None:
    assert parse_dimensions(value) == (8, 8)

@pytest.mark.parametrize("value", [" 8x8", "0x5", "8x", "-1x2", "8x8x8", (8, 0), (True, 2), "8.5x1"])
def test_bad_dimensions(value) -> None:
    with pytest.raises(NotationError) as info:
        parse_dimensions(value)
    assert info.value.code == "invalid_dimensions" and info.value.field == "dimensions"

def test_row_count() -> None:
    with pytest.raises(FitError) as info:
        fit(ZoneNotation("rgb").parse({"pixels": ["A", "A"], "palette": PAL}), 1, 3, "linear")
    assert info.value.code == "row_count_mismatch" and info.value.placeholders == {"expected": "3", "actual": "2"}
```

- [ ] **Step 2: Run to see it fail.** Expected: `ImportError`.
- [ ] **Step 3: Implement `dimensions.py` and the linear part of `fit.py`.**

```
fixed = number of plain letters + sum of letter widths + number of Keep tokens
L = width - fixed;  gaps = [g for g in tokens if isinstance(g, Gap)]
if L < 0: row_too_long (placeholders row, needed=fixed, width)
if a Star is present: lay out the tokens before it (no gaps can be there), then repeat that zone sequence until width, truncating
elif not gaps and L > 0: row_too_short
else: sizes = largest_remainder(L, [g.count for g in gaps])
largest_remainder: shares = [total*w for w in weights]; floors = [s // sum(weights) for s in shares]
  remainders = [s % sum(weights) ...]; hand out total - sum(floors) extra zones by (-remainder, index)
'-' gap of n zones repeats the previous zone's cell (a letter's color, or None after '?')
'~' gap of n zones between letters X and Y gives Blend(X, Y, Fraction(j, n + 1)) for j = 1..n
```

  A row that starts with `-` or `~`, or ends with `~`, raises `seam_gap_on_linear` on a linear layout.

- [ ] **Step 4: Run tests and pyright.** Expected: PASS.
- [ ] **Step 5: Docs.** Write `docs/site/notation/fitting.md` (largest remainder with worked numbers for `A--B----C` on 16, ties, zero-zone gaps, `*`, blend positions). Write `docs/site/tutorial.md`, which teaches the notation in order: one letter, a palette, `-`, `/`, `~`, `?`, `*`, matrices as several rows, then the other forms. Every example is YAML plus the zones it produces. Add the Step 1 examples to `spec/conformance/pixels.json`.
- [ ] **Step 6: Commit** with `git commit -s -m "feat: fit pixels rows deterministically by largest remainder"`.

---

### Task 9: Loops, `gradient`, `segments` and `colors` fitting

**Files:**
- Modify: `src/led_zone_notation/fit.py`
- Create: `tests/test_fit_forms.py`, `docs/site/notation/loops.md`

**Interfaces:**
- Consumes: Task 8's `fit`, `Blend`, `largest_remainder`.
- Produces: `fit` handles every form and both layouts.

- [ ] **Step 1: Write the failing tests** (HSBK working; `hue(c)` reads `c.hue`, or `blend(...)` resolves a `Blend` via Task 6)

```python
R, G, B = HSBK(0, 100, 100, 3500), HSBK(120, 100, 100, 3500), HSBK(240, 100, 100, 3500)
zn = ZoneNotation("hsbk")
PAL = {"R": R.to_dict(), "G": G.to_dict(), "B": B.to_dict()}
def hues(cells): return [round(float(resolve(c).hue), 6) for c in cells]   # resolve: Blend -> blend(...)

def test_loop_seam_blend() -> None:
    cells = fit(zn.parse({"pixels": ["~R~~G~~B~"], "palette": PAL}), 9, 1, "loop")[0]
    assert hues(cells) == [320, 0, 40, 80, 120, 160, 200, 240, 280]

def test_loop_leading_dash_repeats_last_letter() -> None:
    cells = fit(zn.parse({"pixels": ["-R--B"], "palette": PAL}), 5, 1, "loop")[0]
    assert cells == (B, R, R, R, B)   # leading gap weight 1, R-gap weight 2: L=3 -> 1, 2

def test_gradient_linear_and_loop() -> None:
    pat = zn.parse({"gradient": [R.to_dict(), G.to_dict(), B.to_dict()]})
    assert hues(fit(pat, 5, 1, "linear")[0]) == [0, 60, 120, 180, 240]
    assert hues(fit(pat, 6, 1, "loop")[0]) == [0, 60, 120, 180, 240, 300]
    assert fit(pat, 3, 2, "linear")[0] == fit(pat, 3, 2, "linear")[1]   # every row the same
    assert hues(fit(pat, 1, 1, "linear")[0]) == [0]                     # width 1 takes the first stop

def test_segments() -> None:
    pat = zn.parse({"segments": [{"start": 0, "end": 30, **R.to_dict()}, {"start": 20, "end": 50, **B.to_dict()}]})
    cells = fit(pat, 10, 1, "linear")[0]
    assert cells[:5] == (R, R, B, B, B) and cells[5:] == (Special.TURN_OFF,) * 5
    wrap = zn.parse({"segments": [{"start": 90, "end": 10, **G.to_dict()}]})
    cells = fit(wrap, 10, 1, "loop")[0]
    assert cells[0] == G and cells[9] == G and cells[1:9] == (Special.TURN_OFF,) * 8
    with pytest.raises(NotationError) as info:
        fit(wrap, 10, 1, "linear")
    assert info.value.code == "invalid_segment" and info.value.column == 0

def test_colors_count() -> None:
    pat = zn.parse({"colors": [R.to_dict(), "use_current", "turn_off", B.to_dict()]})
    assert fit(pat, 2, 2, "linear") == ((R, None), (Special.TURN_OFF, B))
    with pytest.raises(FitError) as info:
        fit(pat, 3, 1, "linear")
    assert info.value.code == "wrong_color_count" and info.value.placeholders == {"expected": "3", "actual": "4"}

def test_degenerate_fits() -> None:
    assert fit(zn.parse({"pixels": ["R~"], "palette": PAL}), 1, 1, "loop")[0] == (R,)
    assert fit(zn.parse({"segments": [{"start": 0, "end": 100, **G.to_dict()}]}), 1, 1, "linear")[0] == (G,)
```

- [ ] **Step 2: Run to see it fail.** Expected: FAIL (`fit` only handles linear `pixels`).
- [ ] **Step 3: Implement.** Gradient positions use `Fraction`: linear `p = i/(W−1)` (0 when W = 1); loop `p = i/W`, with stop k at `k/S` and the last interval running from stop S−1 back to stop 0. One stop fills every zone. Segments test the midpoint `Fraction(2*i + 1, 2*W) * 100`; on a loop, `start > end` covers `p ≥ start or p < end`. The seam gap on a loop:

```
trailing '~' run (count a) and leading '~' run (count b) form ONE gap of weight a + b, from the row's
last letter X to its first letter Y. Fit it with every other gap: n = its largest-remainder size.
Split n between the trailing part and the leading part with largest_remainder(n, [a, b]); ties go
to the trailing part (it's listed first). Trailing zones are Blend(X, Y, j/(n+1)) for j = 1..nt, at
the end of the row. Leading zones continue with j = nt+1..n, at the start of the row.
A leading '-' run is its own gap repeating the row's last letter; with no letter in the row it is
nothing_to_repeat. A trailing '~' with no leading '~' is a seam gap with b = 0, and the reverse.
```

- [ ] **Step 4: Run tests and pyright.** Expected: PASS.
- [ ] **Step 5: Docs.** Write `docs/site/notation/loops.md` (when to use `loop`, the seam gap, loop gradients, wrapping segments, with Mirror rings and lanterns as examples). Add the Step 1 cases to `spec/conformance/forms.json`. Update `SPEC.md` sections 5 and 6 with the seam-split rule exactly as written above.
- [ ] **Step 6: Commit** with `git commit -s -m "feat: fit gradients, segments, colors and loop layouts"`.

---

### Task 10: Output, `Zones` and the conformance runner

**Files:**
- Create: `src/led_zone_notation/output.py`, `tests/test_output.py`, `tests/test_conformance.py`, `docs/site/api.md`
- Modify: `pattern.py` (add `Pattern.output`), `__init__.py` (export `Zones`)

**Interfaces:**
- Consumes: `fit`, `blend`, the conversions.
- Produces:

```python
@dataclass(frozen=True, slots=True)
class Zones:
    width: int; height: int; color_type: Literal["hsbk", "rgb", "cie"]
    rows: tuple[tuple[HSBK | RGB | XY | None, ...], ...]
    notation_version: str
    def flat(self) -> tuple[HSBK | RGB | XY | None, ...]
    def to_dict(self) -> dict[str, object]
    # {"notation_version", "width", "height", "color_type", "rows"}; colors as HSBK/XY dicts, RGB lists, None

class Pattern:   # added method
    @overload
    def output(self, *, dimensions: str | tuple[int, int], layout: Layout = "linear",
               color_type: Literal["hsbk", "rgb", "cie"] | None = None,
               format: Literal["python"] = "python") -> Zones: ...
    @overload
    def output(self, *, dimensions: str | tuple[int, int], layout: Layout = "linear",
               color_type: Literal["hsbk", "rgb", "cie"] | None = None,
               format: Literal["json"]) -> str: ...
```

  Resolution: a `Blend` becomes `blend(...)`. An unblended `TURN_OFF` becomes `HSBK(0, 0, 0, 3500)`, `RGB(0, 0, 0)` or `XY(0.3127, 0.3290, 0.0)`. Conversion goes through `RGBf` for `cie` and across models, and RGB is rounded half-even only at output. `"json"` is exactly `json.dumps(zones.to_dict())`. Bad `layout`, `color_type` or `format` values are plain `ValueError`s.

- [ ] **Step 1: Write the failing tests**

```python
def test_output_python_and_json() -> None:
    pat = ZoneNotation("hsbk").parse({"pixels": ["R~~B"], "palette": {"R": {"hue": 0, "saturation": 100}, "B": {"hue": 240, "saturation": 100}}})
    zones = pat.output(dimensions="4x1")
    assert zones.color_type == "hsbk" and [z.hue for z in zones.flat()] == [0, 320, 280, 240]
    rgb = pat.output(dimensions="4x1", color_type="rgb")
    assert rgb.flat()[0] == RGB(255, 0, 0)
    text = pat.output(dimensions="4x1", color_type="rgb", format="json")
    assert json.loads(text) == rgb.to_dict()
    assert json.loads(text)["rows"][0][0] == [255, 0, 0] and json.loads(text)["notation_version"] == "1.0"

def test_turn_off_and_keep_output() -> None:
    pat = ZoneNotation("rgb").parse({"colors": ["turn_off", "use_current"]})
    assert pat.output(dimensions="2x1", color_type="hsbk").flat() == (HSBK(0, 0, 0, 3500), None)
    assert pat.output(dimensions="2x1", color_type="cie").flat()[0] == XY(0.3127, 0.3290, 0.0)
    assert json.loads(pat.output(dimensions="2x1", format="json"))["rows"] == [[[0, 0, 0], None]]

def test_hsbk_round_trip_is_exact() -> None:
    zn = ZoneNotation("hsbk")
    original = zn.parse({"gradient": [{"hue": 10, "saturation": 90, "brightness": 40, "kelvin": 2700}, "turn_off"]})
    zones = original.output(dimensions="7x1")
    again = zn.parse({"colors": [c.to_dict() for c in zones.flat()]}).output(dimensions="7x1")
    assert again == zones
```

  `tests/test_conformance.py` loads every case under `spec/conformance/`, runs `ZoneNotation(case.color_type, **case.options).parse(data).output(dimensions=…, layout=…, color_type=output_color_type)`, and compares `to_dict()["rows"]` with the Global Constraints tolerances (layout and `null` exactly). Error cases compare `code`, `field`, `row` and `column` exactly. Parametrize it by case name.

- [ ] **Step 2: Run to see it fail.** Expected: `ImportError`.
- [ ] **Step 3: Implement `output.py` and `Pattern.output`.**
- [ ] **Step 4: Run the whole suite**, with `uv run pytest -v`. Expected: PASS, every conformance case included.
- [ ] **Step 5: Conversion conformance cases.** Write `spec/conformance/conversions.json`: for each pair of working and output models (hsbk→rgb, hsbk→cie, rgb→hsbk, rgb→cie), one-zone `colors` cases covering red, a 50%-brightness blue, 2700 K, 4000 K and 6500 K whites, `#ff8000` and an xy input. Generate the expected values with the reference implementation, and check each one by eye against Task 4's tests and HA's published values before freezing it. Then the README's example and `docs/site/api.md` (mkdocstrings for `ZoneNotation`, `Pattern`, `Zones`, `HSBK`, `RGB`, `XY` and the errors, plus a short "Typical use" section with `>>>` doctests).
- [ ] **Step 6: Run `uv run pytest` again** (the doctests in the docs now run). Expected: PASS.
- [ ] **Step 7: Commit** with `git commit -s -m "feat: output zones as dataclasses or JSON and run conformance cases"`.

---

### Task 11: Text preview (`describe`)

**Files:**
- Create: `src/led_zone_notation/preview/__init__.py`, `preview/keys.py`, `preview/text.py`, `tests/test_describe.py`, `tests/test_properties.py`, `docs/site/previews.md`
- Modify: `notation.py` (add `describe`), `pattern.py` (add `Pattern.describe`), `__init__.py` (export `Preview`)

**Interfaces:**
- Produces:

```python
@dataclass(frozen=True, slots=True)
class Preview:
    notation_version: str; pixels: tuple[str, ...]; palette: dict[str, object]
    def to_dict(self) -> dict[str, object]   # {"notation_version", "pixels": list, "palette"}

class ZoneNotation:
    def describe(self, zones: Zones | Sequence[object | None], *, dimensions: str | tuple[int, int],
                 layout: Layout = "linear", color_type: Literal["hsbk", "rgb", "cie"] | None = None) -> Preview
class Pattern:
    def describe(self, *, dimensions, layout="linear", color_type=None) -> Preview
def color_initial(c: WorkingColor, rgb_white_kelvin: int) -> str     # keys.py
def assign_keys(initials: Sequence[str]) -> list[str]                # keys.py
```

  Algorithm (the spec's "Text preview" section, with one correction): a `-` run is compared against its **anchor letter's** colour, not against the previous zone, so slow drift can't build up and parsing back repeats the anchor exactly.

```
convert each zone to the working model (Zones values via parse_color of their dict/list form)
for each row:
  a = 0; emit letter(z0) or '?'
  while a < W - 1:
    if z[a] is None or z[a+1] is None: emit letter(z[a+1]) or '?'; a += 1; continue
    j = farthest index in a+2..W-1 such that no zone in a..j is None, z[j] is not within ΔE 1 of z[a], and
        every k in a+1..j-1 is within ΔE 1 of blend(z[a], z[j], Fraction(k - a, j - a))
    if j exists: emit '~' * (j - a - 1) + letter(z[j]); a = j
    elif within(z[a+1], z[a]): emit '-'; z[a+1] := z[a]  (the anchor stays); a += 1
    else: emit letter(z[a+1]); a += 1
merge letter colors: groups in order of first appearance; a colour joins the first group whose
  representative is within tolerance, starting at 1.0 and stepping through 2, 3, 5, 8, 13, 21, … until
  the number of groups is ≤ 62
keys: color_initial per group (K if max channel < 5% of 255; W if HSV saturation < 20%; otherwise by hue:
  R [345,15) O [15,45) Y [45,75) G [75,165) C [165,195) B [195,255) P [255,285) M [285,345)),
  then assign_keys: try upper initial, then lower initial, then the first free key of A–Z, a–z, 0–9
palette values in color_type form: HSBK dict, "#rrggbb", or XY dict
```

  "Within ΔE 1" means `delta_e_2000(to_lab(a), to_lab(b)) <= 1.0`.

- [ ] **Step 1: Write the failing tests**

```python
zn = ZoneNotation("hsbk")
def test_fade_and_run() -> None:
    zones = zn.parse({"pixels": ["R~~~~~~~~~~~~~~B"], "palette": {"R": "red", "B": "blue"}}).output(dimensions="16x1")
    prev = zn.describe(zones, dimensions="16x1", color_type="rgb")
    assert prev.pixels == ("R~~~~~~~~~~~~~~B",) and prev.palette == {"R": "#ff0000", "B": "#0000ff"}
    runs = zn.describe(["red"] * 4 + [None] * 2 + ["blue"] * 2, dimensions="8x1")
    assert runs.pixels == ("R---??B-",)

def test_keys_fall_back() -> None:
    assert assign_keys(["R", "R", "R", "G"]) == ["R", "r", "A", "G"]

def test_many_colors_merge_and_stay_single_characters() -> None:
    colors = [{"hue": h, "saturation": 100} for h in range(0, 360, 3)]   # 120 distinct, too many to keep
    prev = zn.describe(colors, dimensions="120x1")
    assert len(prev.palette) <= 62 and all(len(k) == 1 for k in prev.palette)
    assert len(prev.pixels[0]) == 120

def test_deterministic_and_versioned() -> None:
    colors = ["red", "#ff8000", None, "blue"]
    assert zn.describe(colors, dimensions="4x1") == zn.describe(colors, dimensions="4x1")
    assert zn.describe(colors, dimensions="4x1").to_dict()["notation_version"] == "1.0"
```

  `tests/test_properties.py` (Hypothesis): for random rows of up to 40 zones drawn from 6 random HSBK colours plus `None`, at widths 1–40, `describe`, then `parse` the preview's `pixels` and `palette`, then `output` at the same dimensions gives every zone within ΔE 1.0 of the original, with `None` exactly. Also: a pattern of only letters and `/` round-trips exactly, and HSBK → RGB → HSBK is exact for saturation 100 and for `rgb_white_kelvin` whites.

- [ ] **Step 2: Run to see it fail.** Expected: `ImportError`.
- [ ] **Step 3: Implement `keys.py`, `text.py`, `ZoneNotation.describe` and `Pattern.describe`.**
- [ ] **Step 4: Run the tests, including properties**, with `uv run pytest tests/test_describe.py tests/test_properties.py -v`. Expected: PASS.
- [ ] **Step 5: Docs.** Write `docs/site/previews.md`, text section: what a preview is for, fades, runs, `?`, merging and its promise, the key order, and the fact that previews aren't exact (use `colors`).
- [ ] **Step 6: Commit** with `git commit -s -m "feat: describe zones as a readable pixels and palette preview"`.

---

### Task 12: Image previews (SVG and PNG)

**Files:**
- Create: `src/led_zone_notation/preview/image.py`, `tests/test_render.py`
- Modify: `notation.py` (add `render`), `pattern.py` (add `Pattern.render`)

**Interfaces:**
- Produces:

```python
@overload
def render(self, zones, *, dimensions, layout: Layout = "linear", image: Literal["svg"] = "svg",
           annotate: bool = False, color_type=None) -> str: ...
@overload
def render(self, zones, *, dimensions, layout: Layout = "linear", image: Literal["png"],
           annotate: Literal[False] = False, color_type=None) -> bytes: ...
```

  The approved look, from the design brainstorm:
  - LED dots with a glow on `#111`, with a 20 px cell;
  - hatched `?` zones;
  - with `annotate`, a monospaced caption of the row's preview `pixels` under each row, and a legend below with one line per key, `KEY: value` in `color_type` form, plus "? leave as is";
  - loop rows drawn as a ring starting at the top and running clockwise, with the caption under the ring.

  Displayed colours come from `RGBf` via Task 4. The PNG uses one shared geometry function, circles without glow or text, and is written with `zlib` and `struct`. `annotate=True` with `image="png"` raises `ValueError("Annotated PNG is not supported yet; use image='svg'.")`.

- [ ] **Step 1: Write the failing tests**

```python
zn = ZoneNotation("hsbk")
colors = ["red", None, "blue"]
def test_svg_plain_and_annotated() -> None:
    svg = zn.render(colors, dimensions="3x1")
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg") and svg.count("<circle") >= 2 and "hatch" in svg
    ann = zn.render(colors, dimensions="3x1", annotate=True, color_type="rgb")
    captions = [t.text for t in ET.fromstring(ann).iter() if t.tag.endswith("text")]
    assert captions[:3] == ["R", "?", "B"]   # one <text> per zone, as in the mockup
    assert "R: [255, 0, 0]" in ann and "? leave as is" in ann

def test_loop_is_a_ring() -> None:
    svg = zn.render(["red"] * 8, dimensions="8x1", layout="loop")
    xs = {round(float(c.get("cx")), 1) for c in ET.fromstring(svg).iter() if c.tag.endswith("circle") and c.get("r")}
    assert len(xs) > 2   # positions vary on both axes, not a straight line

def test_png_decodes() -> None:
    data = zn.render(colors, dimensions="3x1", image="png")
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and b"IHDR" in data and b"IEND" in data
    width, height = struct.unpack(">II", data[16:24])
    assert width > 0 and height > 0

def test_annotated_png_not_supported() -> None:
    with pytest.raises(ValueError, match="Annotated PNG is not supported yet"):
        zn.render(colors, dimensions="3x1", image="png", annotate=True)
```

  The caption is one `<text>` per zone, centred under its dot; the legend lines follow it. Parsing with `xml.etree` is fine here because the input is the library's own output.

- [ ] **Step 2: Run to see it fail.** Expected: `AttributeError: 'ZoneNotation' object has no attribute 'render'`.
- [ ] **Step 3: Implement `image.py`, `ZoneNotation.render` and `Pattern.render`.**
- [ ] **Step 4: Run tests and pyright.** Expected: PASS.
- [ ] **Step 5: Look at it.** Write three SVGs to `.scratch/`: the 16-zone fade, the `RRRR????BBBB` strip, and the 8×4 Tile from the spec, each annotated. Also write an 8-zone loop. Open them in a browser and compare them with the look described above. Fix any clipping or overlap.
- [ ] **Step 6: Docs.** Add the image section to `docs/site/previews.md`, covering plain, `annotate`, loops, PNG limits and color types.
- [ ] **Step 7: Commit** with `git commit -s -m "feat: render LED-dot SVG and PNG previews"`.

---

### Task 13: Docs images built by the library

**Files:**
- Create: `scripts/build_doc_images.py`, `docs/site/examples/*.yaml`, `tests/test_doc_examples.py`
- Modify: every docs page that shows a notation example (embed its image), `.github/workflows/docs.yml` (drop the guard from Task 2)

**Interfaces:**
- Example file format, one per example:

```yaml
# docs/site/examples/rainbow-loop.yaml
dimensions: 24x1
layout: loop
color_type: hsbk
data:
  pixels: ["R~~~O~~~Y~~~G~~~B~~~V~~~"]
  palette: {R: red, O: orange, Y: yellow, G: green, B: blue, V: violet}
```

  The script renders `docs/site/examples/<name>.svg` with `annotate=True` for every example. Pages embed it with `![…](examples/<name>.svg)` next to the YAML, which is pulled in with a snippet include so the two can't diverge. The SVGs are gitignored and built in CI.

- [ ] **Step 1: Write the failing test**

```python
def test_every_doc_example_parses_and_renders() -> None:
    examples = sorted((ROOT / "docs/site/examples").glob("*.yaml"))
    assert len(examples) >= 12
    for path in examples:
        ex = yaml.safe_load(path.read_text())   # PyYAML is a dev dependency only (`uv add --dev pyyaml`)
        svg = ZoneNotation(ex["color_type"]).parse(ex["data"]).render(dimensions=ex["dimensions"], layout=ex.get("layout", "linear"), annotate=True)
        assert svg.startswith("<svg")
```

  Examples stay in YAML because that is what Home Assistant users write. `scripts/build_doc_images.py` also uses PyYAML; it runs under `uv run` with the dev group, so the runtime stays dependency-free.

- [ ] **Step 2: Run to see it fail** (no examples yet).
- [ ] **Step 3: Write the examples and the script.** At least one example for each operator, each form, a loop, a matrix (the spec's Tile), the Halloween strip from the `lifx.set_zones` spec, and a `turn_off` fade. Embed them in the tutorial, operators, forms, loops and previews pages.
- [ ] **Step 4: Run the test, then build the site.** Run `uv run pytest tests/test_doc_examples.py -v && uv run scripts/build_doc_images.py && uv run zensical build`. Expected: PASS, and the site builds with images and no warnings.
- [ ] **Step 5: Read the docs as a newcomer.** Open the built site, read the tutorial top to bottom, and fix any page that assumes knowledge it hasn't taught yet.
- [ ] **Step 6: Commit** with `git commit -s -m "docs: render every notation example with the library's own previews"`.

---

### Task 14: Releases with release-please

Releases go through a release PR, so nobody runs a release tool by hand and merges to `main` never publish on their own. release-please keeps one open PR that collects every conventional commit since the last release and shows the next version and changelog. Merging that PR, whenever a batch is ready, tags, creates the GitHub release and publishes to PyPI.

**Files:**
- Create: `release-please-config.json`, `.release-please-manifest.json`, `.github/workflows/release.yml`, `docs/site/contributing.md`, `tests/test_release_config.py`

**Interfaces:**
- Consumes: Task 1's dynamic version (`__version__` in `src/led_zone_notation/__init__.py`, marked `# x-release-please-version`), and Task 2's `docs/site/changelog.md`.
- `release-please-config.json`:

```json
{
  "$schema": "https://raw.githubusercontent.com/googleapis/release-please/main/schemas/config.json",
  "release-type": "python",
  "include-component-in-tag": false,
  "bump-minor-pre-major": true,
  "bump-patch-for-minor-pre-major": false,
  "initial-version": "0.1.0",
  "changelog-path": "docs/site/changelog.md",
  "packages": {
    ".": {
      "package-name": "led-zone-notation",
      "extra-files": [{"type": "generic", "path": "src/led_zone_notation/__init__.py"}]
    }
  }
}
```

  `.release-please-manifest.json` is `{}` until the first release, so `initial-version` gives 0.1.0. Tags are `v0.1.0`, with no component prefix.
- `release.yml`, on push to `main`:
  - Job `release-please`, with permissions `contents: write` and `pull-requests: write`, runs `googleapis/release-please-action` (latest major, pinned by SHA) with `token: ${{ secrets.RELEASE_PLEASE_TOKEN || github.token }}`. It outputs `release_created` and `tag_name`. A release PR opened with the default `github.token` doesn't trigger CI, which is why the token can be overridden.
  - Job `publish`, with `needs: release-please` and `if: needs.release-please.outputs.release_created == 'true'`. It uses environment `pypi` and permissions `id-token: write` and `contents: write`. It checks out `tag_name`, runs `uv build`, publishes with `pypa/gh-action-pypi-publish` (trusted publishing, no token), then attaches `dist/*` with `gh release upload "$TAG" dist/*`.
  - Pin actions as lifx-async does.

- [ ] **Step 1: Write the failing config test**

```python
# tests/test_release_config.py
import json, pathlib, re
import led_zone_notation

ROOT = pathlib.Path(__file__).parent.parent

def test_release_please_config() -> None:
    config = json.loads((ROOT / "release-please-config.json").read_text())
    assert config["release-type"] == "python" and config["initial-version"] == "0.1.0"
    assert config["changelog-path"] == "docs/site/changelog.md"
    extra = config["packages"]["."]["extra-files"]
    assert {"type": "generic", "path": "src/led_zone_notation/__init__.py"} in extra
    assert isinstance(json.loads((ROOT / ".release-please-manifest.json").read_text()), dict)

def test_version_marker_is_where_release_please_looks() -> None:
    init = (ROOT / "src/led_zone_notation/__init__.py").read_text()
    assert re.search(r'^__version__ = "[^"]+"  # x-release-please-version$', init, re.M)
    assert re.fullmatch(r"\d+\.\d+\.\d+", led_zone_notation.__version__)
```

- [ ] **Step 2: Run it to see it fail**

Run: `uv run pytest tests/test_release_config.py -v`
Expected: FAIL with `FileNotFoundError` for `release-please-config.json`.

- [ ] **Step 3: Write the two config files and `release.yml`**

- [ ] **Step 4: Run the test and check the workflow**

Run: `uv run pytest tests/test_release_config.py -v && uvx --from actionlint-py actionlint .github/workflows/release.yml`
Expected: PASS, and no actionlint findings.

- [ ] **Step 5: Write `docs/site/contributing.md`**, covering:
  - the docs-first rule and the `no-docs` label;
  - conventional commits and `git commit -s`, and which types change the version (`feat` is minor and `fix` is patch before 1.0.0; `!` or `BREAKING CHANGE` is minor before 1.0.0 and major after);
  - how to add a conformance case;
  - how releases work: release-please keeps a release PR up to date; a maintainer merges it when a batch is ready, which tags, releases and publishes; nothing else releases;
  - the notation versioning rules.

- [ ] **Step 6: Run the full check**

Run: `uv run ruff format --check . && uv run ruff check . && uv run pyright && uv run pytest && uv run zensical build`
Expected: everything passes, with coverage at 100%.

- [ ] **Step 7: Commit** with `git commit -s -m "ci: release through release-please PRs with trusted publishing"`.

---

## After the plan (manual, for the user)

These are outward-facing, so they're not tasks for an agent:
1. Add the PyPI trusted publisher for `release.yml` with environment `pypi`, and create that environment in the repository settings.
   Optionally add a `RELEASE_PLEASE_TOKEN` secret (a GitHub App or fine-grained token with contents and pull-request write access) so CI runs on release PRs.
2. Enable GitHub Pages from Actions.
3. Create the `no-docs` label.
4. Merge the first release PR when ready, after checking it proposes 0.1.0.
5. Then apply the nine `lifx.set_zones` spec changes listed in the design, with the user's go-ahead.
