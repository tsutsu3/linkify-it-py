"""Compare case-insensitive matching with linkify-it 6.1.2 for all BMP chars.

Needs Node.js and `npm ci` in test/upstream. Run from the repository root:

    uv run python lab/case_pairs.py

The port takes the characters treated as the same case from a table
generated from one Unicode version. Characters whose group differs from
Node.js are data differences. The other differences are logic differences.

Pass --data to also list the characters with other case groups.
"""

import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

from linkify_it import REBuilder
from linkify_it._case_data import SAME_CASE_CHARS
from linkify_it._case_data import UNIDATA_VERSION as CASE_DATA_VERSION
from linkify_it.rebuilder import _FLAGS_I

ROOT = Path(__file__).parent


def cased_chars() -> list[str]:
    chars = []
    for i in range(0x10000):
        if 0xD800 <= i < 0xE000:
            continue
        c = chr(i)
        if c.upper() != c or c.lower() != c:
            chars.append(c)
    return chars


def matches(pattern: re.Pattern[str], text: str) -> list[str]:
    # The patterns are composed with the `i` flag, as in get_schema_search and
    # get_tld_search.
    return re.findall(re.compile(pattern.pattern, _FLAGS_I), text)


def run_port(chars: list[str]) -> dict[str, dict[str, Any]]:
    text = "".join(chars)

    result: dict[str, dict[str, Any]] = {}
    for c in chars:
        result[c] = {
            "schema_names": matches(
                REBuilder({"schema_names": [c]}).get_schema_names(), text
            ),
            "tld": matches(REBuilder({"tlds": [c]}).get_tld(), text),
        }
    return result


def run_upstream(chars: list[str]) -> dict[str, Any]:
    proc = subprocess.run(
        ["node", str(ROOT / "case_pairs.cjs")],
        input=json.dumps({"chars": chars}),
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    result: dict[str, Any] = json.loads(proc.stdout)
    return result


def compare(
    port: dict[str, dict[str, Any]], upstream: dict[str, dict[str, Any]], name: str
) -> list[tuple[str, str, str]]:
    """Return (side, a, b) for each pair that only one side matches."""
    diffs = []
    for a in sorted(port):
        port_matches = set(port[a][name])
        upstream_matches = set(upstream[a][name])
        for b in sorted(port_matches ^ upstream_matches):
            side = "port" if b in port_matches else "linkify-it"
            diffs.append((side, a, b))
    return diffs


def code(c: str) -> str:
    return f"{c} U+{ord(c):04X}"


def js_groups(js_chars: dict[str, dict[str, Any]]) -> dict[str, str]:
    """Group the non-ASCII characters by Canonicalize of Node.js."""
    groups: dict[str, list[str]] = {}
    for c in sorted(js_chars):
        upper = js_chars[c]["upper"]
        canonical = upper
        # Same rules as support/generate_case_data.py.
        if len(upper) != 1 or (ord(c) >= 128 and ord(upper) < 128):
            canonical = c
        groups.setdefault(canonical, []).append(c)

    result = {}
    for chars in groups.values():
        for c in chars:
            if ord(c) >= 128:
                result[c] = "".join(chars)
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--data",
        action="store_true",
        help="list the characters with other case groups",
    )
    args = parser.parse_args()

    # Add the characters of the table too. They may not be cased in this Python.
    upstream = run_upstream(sorted({*cased_chars(), *SAME_CASE_CHARS}))
    js_chars = upstream["chars"]
    # The cased characters of both Unicode versions.
    js_sorted_chars = sorted(js_chars)
    py_chars = run_port(js_sorted_chars)

    # Characters whose case group differs between the table and Node.js.
    js_group = js_groups(js_chars)
    diff_data = set()
    for c in js_sorted_chars:
        if ord(c) < 128:
            continue
        if SAME_CASE_CHARS.get(c, c) != js_group[c]:
            diff_data.add(c)

    print(f"Python {sys.version.split()[0]} (Unicode {unicodedata.unidata_version})")
    print(f"Case table (Unicode {CASE_DATA_VERSION})")
    print(f"Node.js (Unicode {upstream['unicode']})")
    print(
        f"{len(js_sorted_chars)} cased characters, "
        f"{len(diff_data)} with other case groups"
    )
    if args.data:
        for c in sorted(diff_data):
            print(
                f"  {code(c)}: table {SAME_CASE_CHARS.get(c, c)}, "
                f"Node.js {js_group[c]}"
            )

    for name in ("schema_names", "tld"):
        logic: list[tuple[str, str, str]] = []
        diff_data_pairs: list[tuple[str, str, str]] = []
        for side, a, b in compare(py_chars, js_chars, name):
            if a in diff_data or b in diff_data:
                diff_data_pairs.append((side, a, b))
            else:
                logic.append((side, a, b))

        print(f"\n{name}: {len(logic)} logic, {len(diff_data_pairs)} data differences")
        for side, a, b in logic:
            print(f"  {code(a)} matches {code(b)} only in {side}")


if __name__ == "__main__":
    main()
