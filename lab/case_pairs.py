"""Compare case-insensitive matching with linkify-it 6.1.2 for all BMP chars.

Needs Node.js and `npm ci` in test/upstream. Run from the repository root:

    uv run python lab/case_pairs.py

Pass --data to also list the characters with other case mappings.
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
            "upper": c.upper(),
            "lower": c.lower(),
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


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--data",
        action="store_true",
        help="list the characters with other case mappings",
    )
    args = parser.parse_args()

    upstream = run_upstream(cased_chars())
    js_chars = upstream["chars"]
    # The cased characters of both Unicode versions.
    js_sorted_chars = sorted(js_chars)
    py_chars = run_port(js_sorted_chars)

    # Characters whose case mapping differs between the two Unicode versions.
    diff_data = set()
    for c in js_sorted_chars:
        same = (
            py_chars[c]["upper"] == js_chars[c]["upper"]
            and py_chars[c]["lower"] == js_chars[c]["lower"]
        )
        if not same:
            diff_data.add(c)

    print(f"Python {sys.version.split()[0]} (Unicode {unicodedata.unidata_version})")
    print(f"Node.js (Unicode {upstream['unicode']})")
    print(
        f"{len(js_sorted_chars)} cased characters, "
        f"{len(diff_data)} with other case mappings"
    )
    if args.data:
        for c in sorted(diff_data):
            py, js = py_chars[c], js_chars[c]
            print(
                f"  {code(c)}: Python {py['upper']}/{py['lower']}, "
                f"Node.js {js['upper']}/{js['lower']} (upper/lower)"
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
