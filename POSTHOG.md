# PostHog's fork of tinycss2

This is PostHog's fork of [Kozea/tinycss2](https://github.com/Kozea/tinycss2).
PostHog uses it to rewrite user-supplied CSS, and needs `serialize()` to give
CSS that parses back to the same tree.

## Patches

The `posthog` branch is the upstream release tag PostHog pins (`v1.5.1`) plus
these patches:

- `Fix serialization of escaped e in units`: cherry-picked from upstream
  `main` (f9a67be), not yet released.
- `Keep blocks open around strings and URLs cut short by EOF`: `{url(x` was
  serialized as `{url(x}`, which parses as a URL whose value is `x}`.
- `Insert comments between more tokens that would merge`: an escaped `u`
  followed by `+a1` gave `u+a1`, a unicode-range; the pair table now follows
  the CSS Syntax serialization table.
- `Escape non-printable characters in serialized URLs`.
- `Follow the specification for bad URL tokens`: `url(a\` and a newline is a
  bad URL, and bad URL remnants consume every valid escape.
- `Serialize the node after "<!" only once`: nested `<!(` made the serializer
  double its work at each level.
- `Read unicode ranges only on request`: `u+1Furl(#/*)` was a unicode-range
  and a URL, but a browser reads an identifier, a dimension and a block whose
  comment hides the text after it. `parse_component_value_list` now gives
  what a browser reads, and `unicode_ranges=True` gives the old tokens for
  the value of a `unicode-range` descriptor.
- `Keep the text of unicode ranges when serializing`: `U+0020-007F` came out
  as `U/**/+0020/**/-007F`, and Chromium drops a `unicode-range` descriptor
  that holds a comment. A sign already keeps a number apart from an
  identifier or a number before it, so no comment goes there. With
  `unicode_ranges=True` an escaped `u` followed by `+a1` now serializes as
  `u+a1`, which that mode reads as a unicode-range. Chromium drops a
  `unicode-range` descriptor written with an escaped `u`, such as
  `\75 +26`, but reads the `u+26` that it serializes to.
- `Escape e in units only before an exponent`: `U+0020-007E` came out as
  `U+0020-007\65 `, and browsers drop a `unicode-range` descriptor that
  holds an escape. A unit like `e` or `e-ff` is no exponent and needs no
  escape. A unit like `e2` or `e-2` still gets one.
- `Test that serialized trees parse back to the same trees`: a round-trip
  property test over the parsing tests and random inputs.

The fork also drops upstream's PyPI release and documentation workflows, and
pins the test workflow's actions to commit SHAs.

## Tags

Each release PostHog uses is an annotated tag `v<upstream version>-posthog.<N>`,
for example `v1.5.1-posthog.1`. Tags are immutable: never move or delete one,
because PostHog's `uv.lock` pins its commit. Fix forward with the next `N`.

The package version carries the same suffix as a local version, for example
`1.5.1+posthog.2`, so it cannot be mistaken for the PyPI release. Bump the
version in `tinycss2/__init__.py` with each tag.

## Rebasing on a new upstream release

```sh
git remote add upstream https://github.com/Kozea/tinycss2.git
git fetch upstream --tags
git checkout -b posthog-vX.Y.Z vX.Y.Z
git cherry-pick vOLD..vOLD-posthog.N   # the upstream tag and the last PostHog tag
```

Drop patches upstream has released, then run `python -m pytest` and
`python -m ruff check`. Point the `posthog` branch at the result, tag it
`vX.Y.Z-posthog.1`, and bump the tag in PostHog's `pyproject.toml`
`[tool.uv.sources]`.

PostHog does not send these patches upstream.
