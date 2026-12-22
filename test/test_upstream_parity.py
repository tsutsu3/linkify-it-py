"""Run the port-only fixtures through linkify-it 6.1.2 as well.

port_links.txt and port_not_links.txt must give the same results as
linkify-it, and divergence_links.txt must give different ones, so that these
files stay true to what upstream does.

Needs Node.js and linkify-it installed with `npm ci` in test/upstream. The
tests are skipped without them, unless LINKIFY_IT_UPSTREAM=1 is set, as in CI.
"""

import json
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import pytest

from .test_port_parity import (
    DIVERGENCE_MAX_LENGTH,
    MAX_LENGTH,
    PORT_LINKS_CUT_AT_MAX_LENGTH,
    PORT_LINKS_MAX_LENGTH,
    PORT_NOT_LINKS_NEWLINE,
    PORT_TLD_LINKS,
    PORT_TLD_NOT_LINKS,
)
from .utils import read_fixture_file

FIXTURE_PATH = Path(__file__).parent / "fixtures"
UPSTREAM_PATH = Path(__file__).parent / "upstream"

# The options test_port_parity.py uses for these fixtures.
UPSTREAM_OPTIONS = {"fuzzyLink": True, "fuzzyIP": True}

UPSTREAM_REQUIRED = os.environ.get("LINKIFY_IT_UPSTREAM") == "1"
UPSTREAM_AVAILABLE = (
    shutil.which("node") is not None
    and (UPSTREAM_PATH / "node_modules" / "linkify-it").is_dir()
)

pytestmark = pytest.mark.skipif(
    not UPSTREAM_AVAILABLE and not UPSTREAM_REQUIRED,
    reason="needs Node.js and `npm ci` in test/upstream",
)

PORT_LINKS = read_fixture_file(FIXTURE_PATH.joinpath("port_links.txt"))
PORT_NOT_LINKS = read_fixture_file(FIXTURE_PATH.joinpath("port_not_links.txt"))
DIVERGENCE_LINKS = read_fixture_file(FIXTURE_PATH.joinpath("divergence_links.txt"))


def run_upstream(cases):
    """Run the cases through linkify-it in one Node process."""
    proc = subprocess.run(
        ["node", str(UPSTREAM_PATH / "run.cjs")],
        input=json.dumps(cases),
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(proc.stdout)


@lru_cache(maxsize=None)
def upstream_results():
    """Run every fixture case through linkify-it."""
    texts = sorted(
        {line for _, line, _ in PORT_LINKS + PORT_NOT_LINKS + DIVERGENCE_LINKS}
        | set(PORT_NOT_LINKS_NEWLINE)
        | {PORT_LINKS_MAX_LENGTH, DIVERGENCE_MAX_LENGTH}
        | {line for _, line in PORT_LINKS_CUT_AT_MAX_LENGTH}
    )
    cases = [{"text": text, "options": UPSTREAM_OPTIONS} for text in texts]
    return dict(zip(texts, run_upstream(cases)))


@lru_cache(maxsize=None)
def upstream_tld_results():
    """Run every TLD case through linkify-it, with the TLD as the only one."""
    pairs = PORT_TLD_LINKS + PORT_TLD_NOT_LINKS
    cases = [
        {"text": line, "options": {"fuzzyLink": True, "tlds": [tld]}}
        for tld, line in pairs
    ]
    return dict(zip(pairs, run_upstream(cases)))


@pytest.mark.parametrize("number,line,expected", PORT_LINKS)
def test_port_links_match_upstream(number, line, expected):
    result = upstream_results()[line]

    assert result["test"] is True
    assert result["matches"][0] == expected


@pytest.mark.parametrize("number,line,expected", PORT_NOT_LINKS)
def test_port_not_links_match_upstream(number, line, expected):
    result = upstream_results()[line]

    assert result["test"] is False
    assert result["matches"] == []


@pytest.mark.parametrize("number,line,expected", DIVERGENCE_LINKS)
def test_divergence_links_differ_from_upstream(number, line, expected):
    result = upstream_results()[line]

    assert result["matches"][:1] != [expected]


def test_port_links_max_length_match_upstream():
    result = upstream_results()[PORT_LINKS_MAX_LENGTH]

    assert result["test"] is True
    assert result["matches"][0] == PORT_LINKS_MAX_LENGTH


@pytest.mark.parametrize("schema,line", PORT_LINKS_CUT_AT_MAX_LENGTH)
def test_port_links_cut_at_max_length_match_upstream(schema, line):
    result = upstream_results()[line]

    assert result["test"] is True
    assert result["matches"][0] == line[: len(schema) + MAX_LENGTH]


@pytest.mark.parametrize("line", PORT_NOT_LINKS_NEWLINE)
def test_port_not_links_newline_match_upstream(line):
    result = upstream_results()[line]

    assert result["test"] is False
    assert result["matches"] == []


def test_divergence_max_length_differs_from_upstream():
    result = upstream_results()[DIVERGENCE_MAX_LENGTH]

    assert result["matches"][:1] != [DIVERGENCE_MAX_LENGTH]


@pytest.mark.parametrize("tld,line", PORT_TLD_LINKS)
def test_port_tld_links_match_upstream(tld, line):
    result = upstream_tld_results()[(tld, line)]

    assert result["test"] is True
    assert result["matches"][0] == line


@pytest.mark.parametrize("tld,line", PORT_TLD_NOT_LINKS)
def test_port_tld_not_links_match_upstream(tld, line):
    result = upstream_tld_results()[(tld, line)]

    assert result["test"] is False
    assert result["matches"] == []
