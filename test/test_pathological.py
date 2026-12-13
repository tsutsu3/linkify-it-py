"""Inputs that used to make the scan loop degrade to O(n^2)."""

import pytest

from linkify_it import LinkifyIt
from linkify_it.main import MAX_LENGTH

TIMEOUT_SECONDS = 10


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
    # ~680 KiB input. The ":" in mailto's prefix is also a valid email-name
    # char, so "mailto:mailto:..." chains into O(n) schema hits, each running
    # the mailto validator to the end of the tail => O(n^2) without a fix.
    LinkifyIt().match("mailto:" * 100000)


@pytest.mark.parametrize("opener", "[({")
@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_repeated_unclosed_path_pairs(opener):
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
def test_should_not_hang_on_repeated_unclosed_pairs_after_schema_links(opener):
    # Same as above, but each link has a schema, so every "http:" hit runs the
    # http: validator over the rest of the text.
    unit = "http://example.com/" + opener
    text = unit * (256 * 1024 // len(unit))

    matches = LinkifyIt().match(text)

    assert matches is not None
    assert len(matches) == text.count(unit)
    assert all(match.raw == "http://example.com/" for match in matches)


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_schema_links_without_separators():
    # ~256 KiB input.
    # Each "://" hit runs the "//" validator to the end of the text => O(n^2).
    text = "http://example.com/a" * (256 * 1024 // len("http://example.com/a"))

    matches = LinkifyIt().match(text)

    assert matches is not None
    assert matches[0].index == 0
    assert matches[0].schema == "http:"


@pytest.mark.timeout(TIMEOUT_SECONDS)
def test_should_not_hang_on_schema_links_joined_by_punctuation():
    # ~256 KiB input.
    # Each "http:" hit runs the http: validator to the end of the text => O(n^2).
    unit = "http://example.com/a,"
    LinkifyIt().match(unit * (256 * 1024 // len(unit)))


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
