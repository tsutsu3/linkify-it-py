"""Inputs that used to make the scan loop degrade to O(n^2)."""

import pytest

from linkify_it import LinkifyIt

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
