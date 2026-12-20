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


# test_schema_at slices the text for every built-in schema prefix in linkify-it.
# A slice is a copy in Python, so built-in validators stop at the same position
# instead.
@pytest.mark.parametrize("unit", ["http: ", "ftp:// ", "// ", "mailto: "])
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_repeated_builtin_schema_prefixes(unit):
    # ~1 MiB input
    text = unit * (1024 * 1024 // len(unit))

    assert LinkifyIt().match(text) is None
