"""Port-only fixtures, kept apart from test_linkify.py so that upstream's own
fixtures stay byte identical with linkify-it and remain diffable on the next
port.

- port_links.txt, port_not_links.txt: regression tests for port bugs, where
  this port gave other results than linkify-it. The expected results are
  linkify-it's.
- divergence_links.txt: deliberate differences from linkify-it.

"""

from pathlib import Path

import pytest

from linkify_it import LinkifyIt

from .utils import read_fixture_file

FIXTURE_PATH = Path(__file__).parent / "fixtures"

# linkify-it does not link these. Python's `$` also matches before a trailing
# newline, so a port that keeps `$` in the email name check takes "a" in front
# of "\n@". The port must use `\Z`.
PORT_NOT_LINKS_NEWLINE = ["a\n@example.com", "foo bar\n@example.com"]

# The port measures max_length in code points, while linkify-it counts UTF-16
# code units. After "http:", "//a.com/" and 4996 emoji fill the 10000-code-unit
# limit. Both link the whole text. With 4997 emoji, linkify-it leaves one out.
PORT_LINKS_MAX_LENGTH = "http://a.com/" + "\U0001f600" * 4996
DIVERGENCE_MAX_LENGTH = "http://a.com/" + "\U0001f600" * 4997

# linkify-it gives the validator text[:pos + max_length]. The built-in schemas
# of the port match up to the same position instead, so the link stops there.
MAX_LENGTH = 10000
PORT_LINKS_CUT_AT_MAX_LENGTH = [
    ("http:", "http://a.com/" + "b" * MAX_LENGTH),
    ("ftp:", "ftp://a.com/" + "b" * MAX_LENGTH),
    ("//", "//a.com/" + "b" * MAX_LENGTH),
]

# Case mismatches in non-ASCII TLDs, as in linkify-it 6.1.2. (TLD to add, text)
# linkify-it treats two characters as the same only if their upper case is the
# same single character. A non-ASCII character never matches an ASCII one.
# Python's re matches more pairs, such as ß and ẞ.
PORT_TLD_LINKS = [
    ("straße", "example.straße"),
    ("рф", "пример.РФ"),
    ("ſk", "example.ſk"),
    ("İx", "example.İx"),
    ("ıx", "example.ıx"),
    # ς and σ have the same upper case Σ
    ("σx", "example.ςx"),
    # ǆ and ǅ have the same upper case Ǆ
    ("ǅx", "example.ǆx"),
]
PORT_TLD_NOT_LINKS = [
    # ß (U+00DF) and ẞ (U+1E9E) look alike.
    # ß has no single upper case character, so linkify-it treats them as different.
    ("straße", "example.straẞe"),
    ("straẞe", "example.straße"),
    # ſ, K (Kelvin sign), İ and ı are never the same as an ASCII letter
    ("ſk", "example.sk"),
    ("\u212aa", "example.ka"),
    ("İx", "example.ix"),
    ("ıx", "example.Ix"),
]


def dummy(_):
    pass


@pytest.mark.parametrize(
    "number,line,expected",
    read_fixture_file(FIXTURE_PATH.joinpath("port_links.txt")),
)
def test_port_links(number, line, expected):
    linkifyit = LinkifyIt({"fuzzy_link": True, "fuzzy_ip": True})

    linkifyit.normalize = dummy

    assert linkifyit.test("\n" + line + "\n") is True
    assert linkifyit.test(line) is True
    assert linkifyit.match(line)[0].url == expected


@pytest.mark.parametrize(
    "number,line,expected",
    read_fixture_file(FIXTURE_PATH.joinpath("port_not_links.txt")),
)
@pytest.mark.parametrize(
    "options", [{"fuzzy_link": True}, {"fuzzy_link": True, "fuzzy_ip": True}]
)
def test_port_not_links(number, line, expected, options):
    linkifyit = LinkifyIt(options)

    linkifyit.normalize = dummy

    assert linkifyit.test(line) is False
    assert linkifyit.match(line) is None


def test_port_links_max_length():
    linkifyit = LinkifyIt({"fuzzy_link": True, "fuzzy_ip": True})

    linkifyit.normalize = dummy

    assert linkifyit.match(PORT_LINKS_MAX_LENGTH)[0].url == PORT_LINKS_MAX_LENGTH


@pytest.mark.parametrize("schema,line", PORT_LINKS_CUT_AT_MAX_LENGTH)
def test_port_links_cut_at_max_length(schema, line):
    linkifyit = LinkifyIt({"fuzzy_link": True, "fuzzy_ip": True})

    linkifyit.normalize = dummy

    assert linkifyit.match(line)[0].url == line[: len(schema) + MAX_LENGTH]


@pytest.mark.parametrize("line", PORT_NOT_LINKS_NEWLINE)
def test_port_not_links_newline(line):
    linkifyit = LinkifyIt({"fuzzy_link": True, "fuzzy_ip": True})

    assert linkifyit.test(line) is False
    assert linkifyit.match(line) is None


@pytest.mark.parametrize("tld,line", PORT_TLD_LINKS)
def test_port_tld_links(tld, line):
    linkifyit = LinkifyIt({"fuzzy_link": True, "tlds": [tld]})

    assert linkifyit.test(line) is True
    assert linkifyit.match(line)[0].text == line


@pytest.mark.parametrize("tld,line", PORT_TLD_NOT_LINKS)
def test_port_tld_not_links(tld, line):
    linkifyit = LinkifyIt({"fuzzy_link": True, "tlds": [tld]})

    assert linkifyit.test(line) is False
    assert linkifyit.match(line) is None


@pytest.mark.parametrize(
    "number,line,expected",
    read_fixture_file(FIXTURE_PATH.joinpath("divergence_links.txt")),
)
def test_divergence_links(number, line, expected):
    linkifyit = LinkifyIt({"fuzzy_link": True, "fuzzy_ip": True})

    linkifyit.normalize = dummy

    assert linkifyit.match(line)[0].url == expected


def test_divergence_max_length():
    linkifyit = LinkifyIt({"fuzzy_link": True, "fuzzy_ip": True})

    linkifyit.normalize = dummy

    assert linkifyit.match(DIVERGENCE_MAX_LENGTH)[0].url == DIVERGENCE_MAX_LENGTH
