"""Run the port-only fixtures through linkify-it 5.0.4 as well.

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

from .utils import read_fixture_file

FIXTURE_PATH = Path(__file__).parent / "fixtures"
UPSTREAM_PATH = Path(__file__).parent / "upstream"

# The options test_port_parity.py uses for these fixtures.
UPSTREAM_OPTIONS = {"fuzzyIP": True}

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


@lru_cache(maxsize=None)
def upstream_results():
    """Run every fixture line through linkify-it in one Node process."""
    texts = sorted(
        {line for _, line, _ in PORT_LINKS + PORT_NOT_LINKS + DIVERGENCE_LINKS}
    )
    cases = [{"text": text, "options": UPSTREAM_OPTIONS} for text in texts]
    proc = subprocess.run(
        ["node", str(UPSTREAM_PATH / "run.cjs")],
        input=json.dumps(cases),
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    return dict(zip(texts, json.loads(proc.stdout)))


@pytest.mark.parametrize("number,line,expected", PORT_LINKS)
def test_port_links_match_upstream(number, line, expected):
    result = upstream_results()[line]

    assert result["pretest"] is True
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
