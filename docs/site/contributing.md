# Contributing

Thanks for helping. This page covers the rules that keep the notation, the
reference reader and the docs in step.

## Docs first

Every change that adds or changes behavior updates the docs in the same pull
request:

- the pages in `docs/site/`;
- `SPEC.md`, when the notation itself changes;
- the conformance cases, when the notation changes (see
  [Adding a conformance case](#adding-a-conformance-case)).

CI enforces the minimum: a pull request that changes anything under `src/`
must also change `docs/site/` or `SPEC.md`. The `no-docs` label turns that
check off for one pull request. A maintainer applies it when a source change
has no effect on behavior, such as an internal refactor or a typing fix.

## Commits

Commits follow [Conventional Commits](https://www.conventionalcommits.org/),
and every commit carries a sign-off:

```sh
git commit -s -m "feat: add a hex shorthand for gray"
```

The commit types decide the next version. Releases are cut from them, so the
type matters.

| Commit | Before 1.0.0 | From 1.0.0 |
|---|---|---|
| `fix:` | patch | patch |
| `feat:` | minor | minor |
| `!` after the type (`feat!:`) or a `BREAKING CHANGE:` footer | minor | major |
| `docs:`, `test:`, `ci:`, `chore:`, `refactor:` | no release on their own | no release on their own |

## Running the checks

```sh
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run pytest
uv run scripts/build_doc_images.py && uv run zensical build --strict
```

`pytest` fails below 100% coverage, and `zensical build --strict` fails on
broken links and missing pages.

## Adding a conformance case

The conformance cases in `spec/conformance/` are language-neutral JSON files.
Any reader in any language can run them, and the Python reference reader runs
every case through `tests/test_conformance.py`.

1. Pick the file that fits: `pixels.json`, `forms.json`, `errors.json`,
   `colors.json` or `conversions.json`. Every `*.json` file in the folder is
   picked up, so a new file needs no registration.
2. Add a case with a unique `name`, a `description`, an `input` and an
   `expect`. The test ids are `<file>-<name>`, so a repeated name inside one
   file is a bug.
3. Use `expect.rows` for a layout, with one array per row. Each zone is an
   HSBK object, an RGB array, an xy object, or `null` for leave as is. Use
   `expect.error` with `code`, `field`, `row` and `column` for a failure.
4. Run `uv run pytest tests/test_conformance.py`.

Colors compare within the tolerances in `SPEC.md` section 11: hue, saturation
and brightness within 0.01, kelvin within 1, RGB channels within 1, and x and
y within 0.0001. Layout and error codes compare exactly, so expected values
you work out by hand must be right to those tolerances. `spec/conformance/README.md`
describes the format in full.

## How releases work

Nobody runs a release tool by hand, and merging to `main` never publishes on
its own.

1. [release-please](https://github.com/googleapis/release-please) watches
   `main` and keeps one release pull request open. It collects every
   conventional commit since the last release and shows the next version and
   the changelog entry.
2. A maintainer merges that pull request when a batch is ready.
3. Merging tags the release (`v0.1.0`, with no prefix), creates the GitHub
   release, publishes the package to PyPI through trusted publishing, and
   attaches the built files to the release.

Nothing else releases. The version lives in one place,
`src/led_zone_notation/__init__.py`, and release-please edits it.

## Notation versions

The notation has its own version, separate from the package version. The
package version says which release of the Python library you have. The
notation version, `NOTATION_VERSION`, says which edition of
[the specification](spec.md) the library reads. A package release can add
features without changing the notation, and the notation can move without a
matching package number.

A request may carry `notation_version`, a string such as `"1.0"`
(`SPEC.md` sections 2 and 9). The reader applies these rules:

- **Absent means "1.0".** A hand-written 1.x pattern never needs the field.
- **A different major version is rejected** with `unsupported_notation_version`.
  Major versions are compared as integers.
- **A newer minor version in the same major version is accepted.** Minor
  versions only add, so a pattern that doesn't use the additions still works.
  Anything the reader doesn't recognize fails with its usual error code.
- A malformed value, anything other than `<major>.<minor>` with one to nine
  ASCII digits in each part, is `invalid_notation_version`.

How a change to `SPEC.md` bumps the notation version:

- A **minor** bump adds to the notation: a new color form or a new operator.
  Existing patterns keep their meaning.
- A **major** bump changes the meaning of existing notation. Every pattern
  written for the new major version must declare `notation_version`.
- A change that only clarifies the wording, with no change to what a reader
  must do, needs no bump.

A notation change always lands together with its `SPEC.md` text, its
conformance cases and the docs, in the same pull request. The notation
version is changed in the spec and in `NOTATION_VERSION`, and the conformance
files carry the version they were written for in `notation_version`. The
commit type follows the package change as usual: a new notation feature is a
`feat:`, and a change that breaks existing patterns is a breaking change.
