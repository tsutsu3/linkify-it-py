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


@pytest.mark.parametrize("line", PORT_NOT_LINKS_NEWLINE)
def test_port_not_links_newline(line):
    linkifyit = LinkifyIt({"fuzzy_link": True, "fuzzy_ip": True})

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


# =============================================================================
# Python-only   Depracated   TODO: delete after
# =============================================================================
@pytest.mark.parametrize(
    "number,line,expected",
    read_fixture_file(FIXTURE_PATH.joinpath("port_links_v2.txt")),
)
def test_port_links_v2(number, line, expected):
    linkifyit = LinkifyIt(options={"fuzzy_ip": True})

    linkifyit.normalize = dummy

    assert linkifyit.pretest(line) is True
    assert linkifyit.test("\n" + line + "\n") is True
    assert linkifyit.test(line) is True
    assert linkifyit.match(line)[0].url == expected


@pytest.mark.parametrize(
    "number,line,expected",
    read_fixture_file(FIXTURE_PATH.joinpath("divergence_links_v2.txt")),
)
def test_divergence_links_v2(number, line, expected):
    linkifyit = LinkifyIt(options={"fuzzy_ip": True})

    linkifyit.normalize = dummy

    assert linkifyit.match(line)[0].url == expected


def test_port_pretest_ignores_non_ascii_digits():
    # The fuzzy IP quick test `\.\d{1,3}\.` must not fire on Unicode digits.
    linkifyit = LinkifyIt(options={"fuzzy_ip": True})

    assert linkifyit.pretest("a.٨.b") is False
