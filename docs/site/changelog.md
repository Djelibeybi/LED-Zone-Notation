# Changelog

## 0.1.0 (2026-11-06)


### ⚠ BREAKING CHANGES

* color_type is now color_mode, Pattern.working is now Pattern.color_mode, and the "cie" color mode is now "xy".
* Pattern.form is removed from the public API, and ZoneNotation.color_type and ZoneNotation.options can no longer be assigned. Preview.palette is a read-only mapping rather than a dict.

### Features

* add color types and conversions between HSBK, RGB, XY and CIELAB ([bc8ed02](https://github.com/Djelibeybi/LED-Zone-Notation/commit/bc8ed02385011aa10424730abab6f999bc226837))
* add error types with stable codes and placeholders ([2f07449](https://github.com/Djelibeybi/LED-Zone-Notation/commit/2f074495c2fb601c9314eeb4f15a87fc135d375d))
* blend colors in the working model ([5deec3b](https://github.com/Djelibeybi/LED-Zone-Notation/commit/5deec3bf2fc7047e520c8ae69d430a9577948801))
* describe zones as a readable pixels and palette preview ([0bbff57](https://github.com/Djelibeybi/LED-Zone-Notation/commit/0bbff5745370b9e636403f7e968c373a89ed74a6))
* fit gradients, segments, colors and loop layouts ([99248fa](https://github.com/Djelibeybi/LED-Zone-Notation/commit/99248fa2d6e3e043d9849de841e7702d4ff97e31))
* fit pixels rows deterministically by largest remainder ([d2263eb](https://github.com/Djelibeybi/LED-Zone-Notation/commit/d2263eb9e612dc321cd63ee112aa8cffaf7ab16b))
* initial LED Zone Notation library ([8e02070](https://github.com/Djelibeybi/LED-Zone-Notation/commit/8e020701e83b3db0bd6e514f12015a34ac67a37a))
* output zones as dataclasses or JSON and run conformance cases ([512cf88](https://github.com/Djelibeybi/LED-Zone-Notation/commit/512cf882c662668ec2b7e6bb6aa88255c0967bd1))
* parse every supported color input form ([74d34e2](https://github.com/Djelibeybi/LED-Zone-Notation/commit/74d34e24d8f7468f5daad4d6feed9219c83963ac))
* parse requests and pixels rows into patterns ([a202e83](https://github.com/Djelibeybi/LED-Zone-Notation/commit/a202e8328307b89e0b204eac5f5d52bbc2158b73))
* render LED-dot SVG and PNG previews ([0e81e72](https://github.com/Djelibeybi/LED-Zone-Notation/commit/0e81e72bddcae2eabeb6a9a6a9aab13a6e292a8f))


### Bug Fixes

* cap PNG size, centre hatching and tighten image tests ([e7a12cf](https://github.com/Djelibeybi/LED-Zone-Notation/commit/e7a12cfbf3ab935d0e1e44640a63b389ee588353))
* check Home Assistant values in SPEC order and harden color parsing ([f44b459](https://github.com/Djelibeybi/LED-Zone-Notation/commit/f44b459291d313dbc876a6ba08e12151b7a64ef9))
* keep blended hue below 360 after float conversion ([baab3cf](https://github.com/Djelibeybi/LED-Zone-Notation/commit/baab3cf519d4b6075cbe00614edb618fcdea981f))
* keep huge dimensions, odd zones and huge options from leaking errors ([64009ac](https://github.com/Djelibeybi/LED-Zone-Notation/commit/64009ac000ca496fff1381aa833d6d383366fde4))
* keep user data from leaking non-library errors ([1cbf805](https://github.com/Djelibeybi/LED-Zone-Notation/commit/1cbf805219f1d48c0d77eae708f20f5b57ab8fe6))
* keep xy conversion finite for tiny y ([b2952cf](https://github.com/Djelibeybi/LED-Zone-Notation/commit/b2952cffe1cf0e6703c8b2f66c1c922d5f5bfbc0))
* tidy zones type error text, cover pixels form, bound huge dimensions ([b6c02d8](https://github.com/Djelibeybi/LED-Zone-Notation/commit/b6c02d8dea8be1f1c2eb8a263c75fc0d5afda15e))


### Performance Improvements

* bound the work of describe without capping its input ([d194f5a](https://github.com/Djelibeybi/LED-Zone-Notation/commit/d194f5ac4ef18e261855ea1dab18bf715b083107))


### Documentation

* add LED Zone Notation 1.0-draft spec, conformance format and docs site ([c03d307](https://github.com/Djelibeybi/LED-Zone-Notation/commit/c03d3074598a1894f6df2e1a89902dcdc44a9bb7))
* align the plan and design with the existing repository ([590f31d](https://github.com/Djelibeybi/LED-Zone-Notation/commit/590f31d233db376a904cad19831138dcb02264af))
* clarify loop seam checks follow parse-time checks ([258f2da](https://github.com/Djelibeybi/LED-Zone-Notation/commit/258f2daacec91c7ce5cfafac9ac1fa1a7f12bebe))
* define the leading-blend seam checks on loops ([2ae97d7](https://github.com/Djelibeybi/LED-Zone-Notation/commit/2ae97d798b0ef7f95594cb8a7164c7a4474421d4))
* fix example color model, turn_off note and doc build checks ([3fcc558](https://github.com/Djelibeybi/LED-Zone-Notation/commit/3fcc55813870ab52deb80704b119165e903eb915))
* match errors.md to the real messages and tidy the spec ([e1b9f4a](https://github.com/Djelibeybi/LED-Zone-Notation/commit/e1b9f4a7949ddbd0c71dcd86d18155a783b958fe))
* pin SPEC 7.1 with conformance cases and scope the preview bound ([953d24b](https://github.com/Djelibeybi/LED-Zone-Notation/commit/953d24b54cef5bee2bca6fc394e121d2704feab5))
* render every notation example with the library's own previews ([e63b33c](https://github.com/Djelibeybi/LED-Zone-Notation/commit/e63b33c78fad8f137cabb9a0347ab6b623e2a096))


### Code Refactoring

* name the color form color_mode, with values hsbk, rgb and xy ([a6a165e](https://github.com/Djelibeybi/LED-Zone-Notation/commit/a6a165e15b398485ae58ec64696b1019bd2d94a7))
* settle the public API before 0.1.0 ([0f75934](https://github.com/Djelibeybi/LED-Zone-Notation/commit/0f75934e3ddadb57e941675edfa4d43c39ac6752))

## Changelog
