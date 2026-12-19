"""Port-only fixtures, kept apart from test_linkify.py so that upstream's own
fixtures stay byte identical with linkify-it and remain diffable on the next
port.

- port_links.txt, port_not_links.txt: regression tests for port bugs, where
  this port gave other results than linkify-it. The expected results are
  linkify-it's.
- divergence_links.txt: deliberate differences from linkify-it.

test_upstream_parity.py runs the same fixtures through linkify-it itself.
"""

from pathlib import Path

import pytest

from linkify_it import LinkifyIt

from .utils import read_fixture_file

FIXTURE_PATH = Path(__file__).parent / "fixtures"


def dummy(_):
    pass


@pytest.mark.parametrize(
    "number,line,expected",
    read_fixture_file(FIXTURE_PATH.joinpath("port_links.txt")),
)
def test_port_links(number, line, expected):
    linkifyit = LinkifyIt(options={"fuzzy_ip": True})

    linkifyit.normalize = dummy

    assert linkifyit.pretest(line) is True
    assert linkifyit.test("\n" + line + "\n") is True
    assert linkifyit.test(line) is True
    assert linkifyit.match(line)[0].url == expected


@pytest.mark.parametrize(
    "number,line,expected",
    read_fixture_file(FIXTURE_PATH.joinpath("port_not_links.txt")),
)
@pytest.mark.parametrize("options", [{}, {"fuzzy_ip": True}])
def test_port_not_links(number, line, expected, options):
    linkifyit = LinkifyIt(options=options)

    linkifyit.normalize = dummy

    assert linkifyit.test(line) is False
    assert linkifyit.match(line) is None


@pytest.mark.parametrize(
    "number,line,expected",
    read_fixture_file(FIXTURE_PATH.joinpath("divergence_links.txt")),
)
def test_divergence_links(number, line, expected):
    linkifyit = LinkifyIt(options={"fuzzy_ip": True})

    linkifyit.normalize = dummy

    assert linkifyit.match(line)[0].url == expected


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
