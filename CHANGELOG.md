# Change Log

## v3.0.0 (2026-12-30)

Port of linkify-it 6.1.2. This release has breaking changes. To upgrade from v2, see the [migration guide](https://linkify-it-py.readthedocs.io/en/latest/migration.html).

Breaking changes ([#100](https://github.com/tsutsu3/linkify-it-py/pull/100)):

- `LinkifyIt()` takes only the options. Register schemas with `.add()`
- `fuzzy_link` is now `False` by default. Links without `http(s)://` need `fuzzy_link`
- Credentials in URLs, such as `http://user:pass@example.com`, need the new `url_auth` option
- `validate` and `normalize` no longer get the `LinkifyIt` instance
- `validate` must be a callable. Regex, string and alias rules are removed
- `validate` gets a window of the text around the prefix, not the whole text ([#107](https://github.com/tsutsu3/linkify-it-py/pull/107))
- Links without a schema cannot have a port
- `linkify.re` is now a `REBuilder`, not a dict
- Remove `pretest()`, `SchemaError` and `linkify_it.ucre`
- Rename the arguments of `test_schema_at()` to `text, schema, pos`

New:

- Add the `url_auth`, `max_length`, `tlds` and `rebuilder` options
- Add `REBuilder` to customize the regexps, and the `linkifyit()` shortcut
- Update `linkify_it.tlds.TLDS` to the IANA list of 2026-12-30
- Recognize IPv6 hosts in URLs and in `mailto:` links

Performance (see the [benchmark](https://linkify-it-py.readthedocs.io/en/latest/benchmark.html)):

- `match()` is about 4 to 6 times faster on the sample texts, and `test()` about 2.5 to 5 times
- The first `match()` in a process is slower, about 54 ms instead of 18 ms

## v2.2.3 (2026-12-19)

Security release: `LinkifyIt.match()` and `LinkifyIt.test()` were quadratic on input like `a$a.a$a.a$a....`.

Security:

- Limit links without a schema and emails without `mailto:` to 10 labels before the TLD. **Behavior change**: `a.b.c.d.e.f.g.h.i.j.example.com` is no longer linkified ([GHSA-whwg-fj98-2r65](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-whwg-fj98-2r65))

Fixes to match linkify-it 5.0.4:

- Match only ASCII digits in ports. **Behavior change**: `٨٠` in `example.com:٨٠` is no longer part of the link ([#98](https://github.com/tsutsu3/linkify-it-py/pull/98))
- Do not fold non-ASCII letters to ASCII in TLDs and email names. **Behavior change**: `example.ıo` and `ſ@example.com` are no longer linkified ([#98](https://github.com/tsutsu3/linkify-it-py/pull/98))
- Fix `tlds(list)` modifying the given list on a later `tlds(..., True)` ([#98](https://github.com/tsutsu3/linkify-it-py/pull/98))
- Update port.yml (linkify-it v5.0.4) and list the differences from linkify-it in README ([#97](https://github.com/tsutsu3/linkify-it-py/pull/97))

## v2.2.2 (2026-12-17)

Security release: `LinkifyIt.match()` and `LinkifyIt.test()` could take exponential time on host names with many punycode labels, and quadratic time with custom schemas that use a regex validator.

- Fix exponential backtracking on host names with repeated `xn--` labels, port of linkify-it 5.0.4 (upstream [GHSA-x9jh-v8j6-qjhm](https://github.com/advisories/GHSA-x9jh-v8j6-qjhm)). **Behavior change**: invalid punycode labels that end in a hyphen, such as `xn--a-.com`, are no longer linkified ([GHSA-fj9h-gqwv-q7cp](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-fj9h-gqwv-q7cp))
- Limit regex validators of custom schemas to 10,000 characters after the prefix. **Behavior change**: a custom schema link with more than 10,000 characters after the prefix is cut at that length ([GHSA-h7gc-wg7m-9242](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-h7gc-wg7m-9242), [#94](https://github.com/tsutsu3/linkify-it-py/pull/94))
- Add support for Python 3.15 ([#90](https://github.com/tsutsu3/linkify-it-py/pull/90)) by [@Jackenmen](https://github.com/Jackenmen)

## v2.2.1 (2026-12-13)

Security release: `LinkifyIt.match()` was quadratic on untrusted input with long or repeated link paths.

- Limit bracket and quote pair scans in a link path ([GHSA-5p95-xj9j-q66f](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-5p95-xj9j-q66f))
- Limit schema validator scans to 10,000 characters. **Behavior change**: a URL with more than 10,000 characters after the schema is cut at that length ([GHSA-86qm-mc9q-cjmp](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-86qm-mc9q-cjmp))

## v2.2.0 (2026-08-29)

- Fix astral-plane Unicode handling in links, including host names and link terminators ([#87](https://github.com/tsutsu3/linkify-it-py/pull/87))
- Drop the runtime dependency on `uc-micro-py` ([#87](https://github.com/tsutsu3/linkify-it-py/pull/87))

## v2.1.1 (2026-08-25)

Security release: `LinkifyIt.match()` was quadratic on untrusted input when linkify is enabled ([GHSA-8m2q-wq3r-6hq8](https://github.com/tsutsu3/linkify-it-py/security/advisories/GHSA-8m2q-wq3r-6hq8)).

- Fix quadratic complexity in `LinkifyIt.match()`, port of linkify-it 5.0.1 and 5.0.2 (upstream [CVE-2026-48801](https://github.com/advisories/GHSA-22p9-wv53-3rq4), [CVE-2026-59887](https://github.com/advisories/GHSA-v245-v573-v5vm)) ([#82](https://github.com/tsutsu3/linkify-it-py/pull/82))
- Match validators at a position instead of slicing the tail, needed because Python 3.10 does not optimize the `^` anchor ([#82](https://github.com/tsutsu3/linkify-it-py/pull/82))
- Allow `;` in the email name, matching linkify-it. **Behavior change**: `a;b@example.com` is now linkified ([#82](https://github.com/tsutsu3/linkify-it-py/pull/82))
- Update port.yml (linkify-it v5.0.2) ([#82](https://github.com/tsutsu3/linkify-it-py/pull/82))

## v2.1.0 (2026-03-01)

- Drop support for EOL Python 3.7, 3.8 ([bd78752](https://github.com/tsutsu3/linkify-it-py/commit/bd78752))
- Drop support for EOL Python 3.9 ([#75](https://github.com/tsutsu3/linkify-it-py/pull/75)) by [@hugovk](https://github.com/hugovk)
- Add support for Python 3.14 ([#75](https://github.com/tsutsu3/linkify-it-py/pull/75)) by [@hugovk](https://github.com/hugovk)
- Migrate to OIDC trusted publishing for PyPI and TestPyPI ([#77](https://github.com/tsutsu3/linkify-it-py/pull/77))
- Add workflow permissions for security hardening ([#77](https://github.com/tsutsu3/linkify-it-py/pull/77))
- Bump GitHub Actions dependencies ([#71](https://github.com/tsutsu3/linkify-it-py/pull/71), [#73](https://github.com/tsutsu3/linkify-it-py/pull/73))

## v2.0.3 (2024-02-04)

- Update port.yml (linkify-it v5.0.0) ([#54](https://github.com/tsutsu3/linkify-it-py/pull/54))
- Fix rtd ([#52](https://github.com/tsutsu3/linkify-it-py/pull/52))
- Add linkify-it-py-demo url ([#51](https://github.com/tsutsu3/linkify-it-py/pull/51))
- Fix package build ([#49](https://github.com/tsutsu3/linkify-it-py/pull/49))

## v2.0.2 (2023-05-02)

- Fix missing files to the test ([#44](https://github.com/tsutsu3/linkify-it-py/pull/44))

## v2.0.1 (2023-05-02)

- Update development tools
- Fix sdist is missing tests

## v2.0.0 (2022-05-07)

- Add `matchAtStart` method to match full URLs at the start of the string.
- Fixed paired symbols (`()`, `{}`, `""`, etc.) after punctuation.
- `---` option now affects parsing of emails  (e.g. `user@example.com---`)

## v1.0.3 (2021-12-18)

- Fixed [#98](https://github.com/markdown-it/linkify-it/issues/98). Don't count `;` at the end of link (when followed with space).

## v1.0.2 (2021-10-09)

- Fix: Schema key containing - not producing matches (#26)

## v1.0.1 (2020-12-18)

- Add manifest
- Add codecov.yml

## v1.0.0 (2020-11-15)

- First release
