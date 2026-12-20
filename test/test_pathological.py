"""Regression tests for slow inputs and the link validation rules they exercise."""

import re

import pytest

from linkify_it import LinkifyIt

TIMEOUT_SECONDS = 10

# linkify-it's default `maxLength`.
MAX_LENGTH = 10000


# =============================================================================
# linkify-it 6.1.2 test/pathological.test.mjs
# =============================================================================
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_fuzzy_links_followed_by_an_email_marker():
    # ~1 MiB input
    LinkifyIt().match("a.com " * 174762 + "@")


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_fuzzy_emails_followed_by_a_link_marker():
    # ~1 MiB input
    LinkifyIt().match("a@b.com " * 131071 + ".com")


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_repeated_mailto_schema_prefixes():
    # ~250 KiB input. The `:` in mailto's prefix is also a valid email-name
    # char, so `mailto:mailto:...` chains into O(n) schema hits, each running
    # the mailto validator to the end of the tail => O(n^2) without a fix.
    LinkifyIt().match("mailto:" * 100000)


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_hosts_with_many_xn_labels():
    # ~2.5 MiB input. Overlapping alternatives for punycode labels caused
    # exponential backtracking when the host match fails.
    LinkifyIt().match(("http://" + "xn--aa." * 10 + "xn--aa_ ") * 30000)


# =============================================================================
# Python-only
# =============================================================================
# GHSA-5p95-xj9j-q66f: quadratic bracket and quote pair scans in a link path.
@pytest.mark.parametrize("opener", "[({")
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_repeated_unclosed_path_pairs(opener):
    # Each opener separates the next fuzzy link and starts an unclosed pair in
    # the preceding path. An unbounded pair scan makes this quadratic.
    unit = opener + "example.com/"
    text = unit * (64 * 1024 // len(unit))

    matches = LinkifyIt({"fuzzy_link": True}).match(text)

    assert matches is not None
    assert len(matches) == text.count(unit)
    assert all(match.raw == "example.com/" for match in matches)


# GHSA-5p95-xj9j-q66f: quadratic bracket and quote pair scans in a link path.
@pytest.mark.parametrize(
    ("opener", "closer", "limit", "keeps_unpaired_opener"),
    [
        ("[", "]", 1000, False),
        ("(", ")", 1000, False),
        ("{", "}", 1000, False),
        ('"', '"', 100, False),
        ("'", "'", 100, True),
    ],
)
def test_path_pair_length_limits(opener, closer, limit, keeps_unpaired_opener):
    prefix = "https://example.com/"
    linkify = LinkifyIt()

    accepted = prefix + opener + "a" * limit + closer
    assert linkify.match(accepted)[0].raw == accepted

    too_long = prefix + opener + "a" * (limit + 1) + closer
    expected = too_long[:-1] if keeps_unpaired_opener else prefix
    assert linkify.match(too_long)[0].raw == expected


# GHSA-86qm-mc9q-cjmp: quadratic schema validator scans to the end of the text.
@pytest.mark.parametrize("opener", "[({")
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_repeated_unclosed_pairs_after_schema_links(opener):
    # Same as above, but each link has a schema, so every "http:" hit runs the
    # http: validator over the rest of the text.
    unit = "http://example.com/" + opener
    text = unit * (256 * 1024 // len(unit))

    matches = LinkifyIt().match(text)

    assert matches is not None
    assert len(matches) == text.count(unit)
    assert all(match.raw == "http://example.com/" for match in matches)


# GHSA-86qm-mc9q-cjmp: quadratic schema validator scans to the end of the text.
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_schema_links_without_separators():
    # ~256 KiB input.
    # Each "://" hit runs the "//" validator to the end of the text => O(n^2).
    text = "http://example.com/a" * (256 * 1024 // len("http://example.com/a"))

    matches = LinkifyIt().match(text)

    assert matches is not None
    assert matches[0].index == 0
    assert matches[0].schema == "http:"


# GHSA-86qm-mc9q-cjmp: quadratic schema validator scans to the end of the text.
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_schema_links_joined_by_punctuation():
    # ~256 KiB input.
    # Each "http:" hit runs the http: validator to the end of the text => O(n^2).
    unit = "http://example.com/a,"
    LinkifyIt().match(unit * (256 * 1024 // len(unit)))


# GHSA-86qm-mc9q-cjmp: quadratic schema validator scans to the end of the text.
@pytest.mark.parametrize("schema", ["http:", "//"])
def test_schema_link_length_limit(schema):
    # A validator scans at most MAX_LENGTH chars after the schema.
    prefix = schema + ("//" if schema != "//" else "") + "example.com/"
    linkify = LinkifyIt()

    accepted = prefix + "a" * (len(schema) + MAX_LENGTH - len(prefix))
    assert linkify.match(accepted)[0].raw == accepted

    too_long = accepted + "a"
    assert linkify.match(too_long)[0].raw == accepted
    assert len(linkify.match(too_long)[0].raw) == len(too_long) - 1


# GHSA-fj9h-gqwv-q7cp (upstream GHSA-x9jh-v8j6-qjhm): exponential backtracking
# on host names with punycode labels.
@pytest.mark.parametrize(
    "link_prefix",
    [
        pytest.param("", id="fuzzy-link"),
        pytest.param("http://", id="http-url"),
        pytest.param(" //", id="protocol-relative-url"),
        pytest.param("mailto:a@", id="mailto-link"),
        pytest.param("a@", id="fuzzy-email"),
    ],
)
@pytest.mark.parametrize("method_name", ["match", "test"])
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_one_punycode_host_candidate_completes_within_timeout(method_name, link_prefix):
    # Check host validation through both public methods for each link format.
    candidate = link_prefix + "xn--aa." * 24 + "xn--aa_ "

    getattr(LinkifyIt({"fuzzy_link": True}), method_name)(candidate)


# GHSA-fj9h-gqwv-q7cp (upstream GHSA-x9jh-v8j6-qjhm): exponential backtracking
# on host names with punycode labels.
@pytest.mark.parametrize(
    "text",
    [
        "http://xn--80ak6aa92e.com/",
        "http://XN--80AK6AA92E.COM/",
        "xn--80ak6aa92e.xn--p1ai",
        "http://foo.xn--aa-bb.com/",
        "user@xn--d1acufc.xn--p1ai",
    ],
)
def test_linkifies_valid_punycode_hosts(text):
    matches = LinkifyIt({"fuzzy_link": True}).match(text)

    assert matches is not None
    assert [match.raw for match in matches] == [text]


# GHSA-fj9h-gqwv-q7cp (upstream GHSA-x9jh-v8j6-qjhm): exponential backtracking
# on host names with punycode labels.
@pytest.mark.parametrize("text", ["http://xn--a-.com/", "xn--a-.com"])
def test_rejects_punycode_labels_with_trailing_hyphens(text):
    assert LinkifyIt({"fuzzy_link": True}).match(text) is None


# GHSA-h7gc-wg7m-9242: quadratic custom schema validator scans.
@pytest.mark.xfail(
    reason="test_schema_at copies text[:pos + max_length] for every prefix, "
    "as linkify-it slices it. Quadratic in Python, where a slice is a copy.",
    run=False,
)
@pytest.mark.parametrize("method_name", ["match", "test"])
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_repeated_custom_schema_prefixes(method_name):
    # The validator rejects each prefix immediately.
    pattern = re.compile(r"[a-z0-9.]+", flags=re.IGNORECASE)

    def validate(text, pos, self):
        match = pattern.match(text, pos)
        return len(match.group(0)) if match else 0

    linkify = LinkifyIt().add("skype:", {"validate": validate})
    text = "skype:-" * (256 * 1024)

    assert not getattr(linkify, method_name)(text)


# GHSA-h7gc-wg7m-9242: quadratic custom schema validator scans.
@pytest.mark.parametrize("method_name", ["match", "test"])
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_custom_schema_tail_scans(method_name):
    # The validator scans up to max_length chars before rejecting each prefix.
    pattern = re.compile(r"\S+(?=\s)")

    def validate(text, pos, self):
        match = pattern.match(text, pos)
        return len(match.group(0)) if match else 0

    linkify = LinkifyIt().add("git:", {"validate": validate})
    text = "git:" * (64 * 1024)

    assert not getattr(linkify, method_name)(text)


# GHSA-h7gc-wg7m-9242: quadratic custom schema validator scans.
def test_custom_schema_link_length_limit():
    # The validator sees at most max_length chars after the schema.
    pattern = re.compile(r"\S+")

    def validate(text, pos, self):
        match = pattern.match(text, pos)
        return len(match.group(0)) if match else 0

    linkify = LinkifyIt().add("git:", {"validate": validate})

    expected_link = "git:" + "a" * MAX_LENGTH
    assert linkify.match(expected_link)[0].raw == expected_link
    assert linkify.match_at_start(expected_link).raw == expected_link

    overlong_input = expected_link + "a"
    assert linkify.match(overlong_input)[0].raw == expected_link
    assert linkify.match_at_start(overlong_input).raw == expected_link


# GHSA-whwg-fj98-2r65: quadratic fuzzy host scans on symbol-separated labels.
@pytest.mark.parametrize("symbol", "$+=^|`")
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_symbol_separated_fuzzy_hosts(symbol):
    unit = f"a{symbol}a."
    text = unit * (64 * 1024 // len(unit)) + " x.com"

    matches = LinkifyIt({"fuzzy_link": True}).match(text)

    assert matches is not None
    assert [match.raw for match in matches] == ["x.com"]


# GHSA-whwg-fj98-2r65: quadratic fuzzy host scans on symbol-separated labels.
@pytest.mark.parametrize("fuzzy_ip", [False, True])
@pytest.mark.parametrize("method_name", ["match", "test"])
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_fuzzy_host_scans_in_public_methods(method_name, fuzzy_ip):
    # Check that both APIs still detect the final link.
    unit = "a$a."
    text = unit * (64 * 1024 // len(unit)) + " x.com"

    linkify = LinkifyIt({"fuzzy_link": True, "fuzzy_ip": fuzzy_ip})

    assert getattr(linkify, method_name)(text)


# GHSA-whwg-fj98-2r65: quadratic fuzzy host scans on symbol-separated labels.
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_symbol_separated_fuzzy_hosts_with_long_labels():
    unit = "a$" * 30 + "a."
    text = unit * (16 * 1024 // len(unit)) + " x.com"

    matches = LinkifyIt({"fuzzy_link": True}).match(text)

    assert matches is not None
    assert [match.raw for match in matches] == ["x.com"]


# GHSA-whwg-fj98-2r65: quadratic fuzzy host scans on symbol-separated labels.
@pytest.mark.parametrize("fuzzy_ip", [False, True])
@pytest.mark.parametrize(
    ("prefix", "max_labels"),
    [
        pytest.param("", 10, id="fuzzy-link"),
        pytest.param("http://", 10, id="http-url"),
        pytest.param("//", 10, id="protocol-relative-url"),
        pytest.param("user@", 4, id="fuzzy-email"),
        pytest.param("mailto:user@", 4, id="mailto-link"),
    ],
)
def test_host_label_limit(prefix, max_labels, fuzzy_ip):
    # The limit counts the labels before the last one.
    linkify = LinkifyIt({"fuzzy_link": True, "fuzzy_ip": fuzzy_ip})

    accepted = prefix + "a." * max_labels + "com"
    matches = linkify.match(accepted)
    assert matches is not None
    assert [match.raw for match in matches] == [accepted]

    assert linkify.match(prefix + "a." * (max_labels + 1) + "com") is None


# =============================================================================
# Python-only   Depracated   TODO: delete after
# =============================================================================
def _regex_validator(pattern, use_compiled_regex):
    return re.compile(pattern, flags=re.IGNORECASE) if use_compiled_regex else pattern


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_fuzzy_links_followed_by_an_email_marker_v2():
    # ~1 MiB input
    LinkifyIt().match("a.com " * 174762 + "@")


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_fuzzy_emails_followed_by_a_link_marker_v2():
    # ~1 MiB input
    LinkifyIt().match("a@b.com " * 131071 + ".com")


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_repeated_mailto_schema_prefixes_v2():
    # ~680 KiB input. The ":" in mailto's prefix is also a valid email-name
    # char, so "mailto:mailto:..." chains into O(n) schema hits, each running
    # the mailto validator to the end of the tail => O(n^2) without a fix.
    LinkifyIt().match("mailto:" * 100000)


@pytest.mark.parametrize("opener", "[({")
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_repeated_unclosed_path_pairs_v2(opener):
    # Each opener separates the next fuzzy link and starts an unclosed pair in
    # the preceding path. An unbounded pair scan makes this quadratic.
    unit = opener + "example.com/"
    text = unit * (64 * 1024 // len(unit))

    matches = LinkifyIt().match(text)

    assert matches is not None
    assert len(matches) == text.count(unit)
    assert all(match.raw == "example.com/" for match in matches)


@pytest.mark.parametrize("opener", "[({")
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_repeated_unclosed_pairs_after_schema_links_v2(opener):
    # Same as above, but each link has a schema, so every "http:" hit runs the
    # http: validator over the rest of the text.
    unit = "http://example.com/" + opener
    text = unit * (256 * 1024 // len(unit))

    matches = LinkifyIt().match(text)

    assert matches is not None
    assert len(matches) == text.count(unit)
    assert all(match.raw == "http://example.com/" for match in matches)


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_schema_links_without_separators_v2():
    # ~256 KiB input.
    # Each "://" hit runs the "//" validator to the end of the text => O(n^2).
    text = "http://example.com/a" * (256 * 1024 // len("http://example.com/a"))

    matches = LinkifyIt().match(text)

    assert matches is not None
    assert matches[0].index == 0
    assert matches[0].schema == "http:"


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_schema_links_joined_by_punctuation_v2():
    # ~256 KiB input.
    # Each "http:" hit runs the http: validator to the end of the text => O(n^2).
    unit = "http://example.com/a,"
    LinkifyIt().match(unit * (256 * 1024 // len(unit)))


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_many_punycode_host_candidates_complete_within_timeout_v2():
    # Check the scan across many URL candidates using the linkify-it 5.0.4 input.
    url_candidate = "http://" + "xn--aa." * 10 + "xn--aa_ "
    LinkifyIt().match(url_candidate * 30000)


@pytest.mark.parametrize(
    "link_prefix",
    [
        pytest.param("", id="fuzzy-link"),
        pytest.param("http://", id="http-url"),
        pytest.param(" //", id="protocol-relative-url"),
        pytest.param("mailto:a@", id="mailto-link"),
        pytest.param("a@", id="fuzzy-email"),
    ],
)
@pytest.mark.parametrize("method_name", ["match", "test"])
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_one_punycode_host_candidate_completes_within_timeout_v2(
    method_name, link_prefix
):
    # Check host validation through both public methods for each link format.
    candidate = link_prefix + "xn--aa." * 24 + "xn--aa_ "

    getattr(LinkifyIt(), method_name)(candidate)


@pytest.mark.parametrize(
    "text",
    [
        "http://xn--80ak6aa92e.com/",
        "http://XN--80AK6AA92E.COM/",
        "xn--80ak6aa92e.xn--p1ai",
        "http://foo.xn--aa-bb.com/",
        "user@xn--d1acufc.xn--p1ai",
    ],
)
def test_linkifies_valid_punycode_hosts_v2(text):
    matches = LinkifyIt().match(text)

    assert matches is not None
    assert [match.raw for match in matches] == [text]


@pytest.mark.parametrize("text", ["http://xn--a-.com/", "xn--a-.com"])
def test_rejects_punycode_labels_with_trailing_hyphens_v2(text):
    assert LinkifyIt().match(text) is None


@pytest.mark.parametrize("symbol", "$+=^|`")
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_symbol_separated_fuzzy_hosts_v2(symbol):
    unit = f"a{symbol}a."
    text = unit * (64 * 1024 // len(unit)) + " x.com"

    matches = LinkifyIt().match(text)

    assert matches is not None
    assert [match.raw for match in matches] == ["x.com"]


@pytest.mark.parametrize("fuzzy_ip", [False, True])
@pytest.mark.parametrize("method_name", ["match", "test"])
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_fuzzy_host_scans_in_public_methods_v2(
    method_name, fuzzy_ip
):
    # Check that both APIs still detect the final link.
    unit = "a$a."
    text = unit * (64 * 1024 // len(unit)) + " x.com"

    assert getattr(LinkifyIt(options={"fuzzy_ip": fuzzy_ip}), method_name)(text)


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_symbol_separated_fuzzy_hosts_with_long_labels_v2():
    unit = "a$" * 30 + "a."
    text = unit * (16 * 1024 // len(unit)) + " x.com"

    matches = LinkifyIt().match(text)

    assert matches is not None
    assert [match.raw for match in matches] == ["x.com"]


@pytest.mark.parametrize("fuzzy_ip", [False, True])
@pytest.mark.parametrize("prefix", ["", "user@"], ids=["fuzzy-link", "fuzzy-email"])
def test_fuzzy_host_label_limit_v2(prefix, fuzzy_ip):
    # The ten-label limit excludes the TLD.
    linkify = LinkifyIt(options={"fuzzy_ip": fuzzy_ip})

    accepted = prefix + "a." * 10 + "com"
    matches = linkify.match(accepted)
    assert matches is not None
    assert [match.raw for match in matches] == [accepted]

    assert linkify.match(prefix + "a." * 11 + "com") is None


@pytest.mark.parametrize("prefix", ["http://", "//", "mailto:user@"])
def test_fuzzy_host_label_limit_does_not_apply_to_schema_links_v2(prefix):
    text = prefix + "a." * 11 + "com"

    matches = LinkifyIt().match(text)

    assert matches is not None
    assert [match.raw for match in matches] == [text]


@pytest.mark.parametrize("use_compiled_regex", [False, True], ids=["str", "re.Pattern"])
@pytest.mark.parametrize("method_name", ["match", "test"])
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_repeated_custom_schema_prefixes_v2(
    method_name, use_compiled_regex
):
    # The regex rejects each prefix immediately.
    linkify = LinkifyIt().add(
        "skype:", {"validate": _regex_validator(r"^[a-z0-9.]+", use_compiled_regex)}
    )
    text = "skype:-" * (256 * 1024)

    assert not getattr(linkify, method_name)(text)


@pytest.mark.parametrize("use_compiled_regex", [False, True], ids=["str", "re.Pattern"])
@pytest.mark.parametrize("method_name", ["match", "test"])
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_custom_schema_tail_scans_v2(
    method_name, use_compiled_regex
):
    # The regex scans the remaining text before rejecting each prefix.
    linkify = LinkifyIt().add(
        "git:", {"validate": _regex_validator(r"^\S+(?=\s)", use_compiled_regex)}
    )
    text = "git:" * (64 * 1024)

    assert not getattr(linkify, method_name)(text)


@pytest.mark.parametrize("use_compiled_regex", [False, True], ids=["str", "re.Pattern"])
def test_custom_schema_link_length_limit_v2(use_compiled_regex):
    # The limit applies to characters after the schema.
    linkify = LinkifyIt().add(
        "git:", {"validate": _regex_validator(r"^\S+", use_compiled_regex)}
    )

    expected_link = "git:" + "a" * MAX_LENGTH
    assert linkify.match(expected_link)[0].raw == expected_link
    assert linkify.match_at_start(expected_link).raw == expected_link

    overlong_input = expected_link + "a"
    assert linkify.match(overlong_input)[0].raw == expected_link
    assert linkify.match_at_start(overlong_input).raw == expected_link


@pytest.mark.parametrize("use_compiled_regex", [False, True], ids=["str", "re.Pattern"])
def test_custom_schema_pattern_starts_after_schema_v2(use_compiled_regex):
    # "^" matches immediately after the schema.
    linkify = LinkifyIt().add(
        "skype:", {"validate": _regex_validator(r"^[a-z0-9.]+", use_compiled_regex)}
    )

    matches = linkify.match("call skype:echo123 or skype:-nope")

    assert [match.raw for match in matches] == ["skype:echo123"]
    assert matches[0].index == len("call ")


@pytest.mark.parametrize(
    ("pattern", "tail", "expected_length"),
    [
        (r"^b", "ab", 0),
        (r"\Ab", "ab", 0),
        (r"(?m)\Ab", "a\nb", 0),
        # These can match after the start, so they must keep using search().
        (r"b", "ab", 1),
        (r"\bb", "a b", 1),
        (r"^x|b", "ab", 1),
        (r"(?m)^b", "a\nb", 1),
        (r"", "ab", 0),
    ],
)
@pytest.mark.parametrize("use_compiled_regex", [False, True], ids=["str", "re.Pattern"])
def test_custom_schema_pattern_anchoring_v2(
    pattern, tail, expected_length, use_compiled_regex
):
    validate = LinkifyIt()._create_validator(
        _regex_validator(pattern, use_compiled_regex)
    )

    assert validate("git:" + tail, len("git:")) == expected_length


def test_invalid_custom_schema_pattern_raises_when_validator_runs_v2():
    # add() accepts the pattern. The error is raised on first use.
    linkify = LinkifyIt().add("git:", {"validate": r"^("})

    with pytest.raises(re.error):
        linkify.match("git:a")


@pytest.mark.parametrize("schema", ["http:", "//"])
def test_schema_link_length_limit_v2(schema):
    # A validator scans at most MAX_LENGTH chars after the schema.
    prefix = schema + ("//" if schema != "//" else "") + "example.com/"
    linkify = LinkifyIt()

    accepted = prefix + "a" * (len(schema) + MAX_LENGTH - len(prefix))
    assert linkify.match(accepted)[0].raw == accepted

    too_long = accepted + "a"
    assert linkify.match(too_long)[0].raw == accepted
    assert len(linkify.match(too_long)[0].raw) == len(too_long) - 1


@pytest.mark.parametrize(
    ("opener", "closer", "limit", "keeps_unpaired_opener"),
    [
        ("[", "]", 1000, False),
        ("(", ")", 1000, False),
        ("{", "}", 1000, False),
        ('"', '"', 100, False),
        ("'", "'", 100, True),
    ],
)
def test_path_pair_length_limits_v2(opener, closer, limit, keeps_unpaired_opener):
    prefix = "https://example.com/"
    linkify = LinkifyIt()

    accepted = prefix + opener + "a" * limit + closer
    assert linkify.match(accepted)[0].raw == accepted

    too_long = prefix + opener + "a" * (limit + 1) + closer
    expected = too_long[:-1] if keeps_unpaired_opener else prefix
    assert linkify.match(too_long)[0].raw == expected
