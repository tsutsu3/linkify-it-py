"""Run lab/case_pairs.py on each Python version and summarize the results.

The port uses a case table generated from one Unicode version, so the results
should not depend on the Python version. Differences from a different Unicode
version than Node.js show up as data differences.

Needs uv, Node.js and `npm ci` in test/upstream. Run from the repository root:

    uv run python lab/case_pairs_versions.py

Pass --data to also show the characters with other case groups.


Results:

    Node.js v24.22.3 (Unicode 17.0)
    schema and tld are logic/data differences.
    other is the number of cased characters with other case groups.

    Python   Unicode  cased  other  schema  tld
    3.10.21  13.0.0   2423   0      0/0     0/0
    3.11.16  14.0.0   2423   0      0/0     0/0
    3.12.14  15.0.0   2423   0      0/0     0/0
    3.13.18  15.1.0   2423   0      0/0     0/0
    3.14.7   16.0.0   2423   0      0/0     0/0
    3.15.3   17.0.0   2423   0      0/0     0/0
"""

import argparse
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from itertools import repeat
from pathlib import Path

ROOT = Path(__file__).parent

PYTHON_VERSIONS = ["3.10", "3.11", "3.12", "3.13", "3.14", "3.15"]

# Lines of the lab/case_pairs.py output.
HEADER_RE = re.compile(r"^Python (\S+) \(Unicode (\S+)\)$", re.M)
NODE_RE = re.compile(r"^Node\.js \(Unicode (\S+)\)$", re.M)
CASED_RE = re.compile(r"^(\d+) cased characters, (\d+) with other", re.M)
DIFF_RE = re.compile(r"^(\w+): (\d+) logic, (\d+) data differences$", re.M)


def run_case_pairs(version: str, flags: list[str]) -> str:
    proc = subprocess.run(
        [
            "uv",
            "run",
            "--isolated",
            "--project",
            str(ROOT.parent),
            "--python",
            version,
            "python",
            str(ROOT / "case_pairs.py"),
            *flags,
        ],
        capture_output=True,
        encoding="utf-8",
        check=True,
    )
    return proc.stdout


def summarize(output: str) -> list[str]:
    header = HEADER_RE.search(output)
    cased = CASED_RE.search(output)
    assert header and cased

    diffs = {name: (logic, data) for name, logic, data in DIFF_RE.findall(output)}
    return [
        header[1],
        header[2],
        cased[1],
        cased[2],
        "/".join(diffs["schema_names"]),
        "/".join(diffs["tld"]),
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--data",
        action="store_true",
        help="show the characters with other case groups",
    )
    args = parser.parse_args()
    flags = ["--data"] if args.data else []

    with ThreadPoolExecutor() as executor:
        outputs = list(executor.map(run_case_pairs, PYTHON_VERSIONS, repeat(flags)))

    node_version = subprocess.run(
        ["node", "--version"], capture_output=True, encoding="utf-8", check=True
    ).stdout.strip()
    node_unicode = NODE_RE.search(outputs[0])

    head = ["Python", "Unicode", "cased", "other", "schema", "tld"]
    rows = [summarize(output) for output in outputs]
    widths = [max(len(row[i]) for row in [head, *rows]) for i in range(len(head))]

    print(f"Node.js {node_version} (Unicode {node_unicode[1]})")
    print("schema and tld are logic/data differences.")
    print("other is the number of cased characters with other case groups.\n")
    for row in [head, *rows]:
        line = "  ".join(cell.ljust(width) for cell, width in zip(row, widths))
        print(line.rstrip())

    # Logic differences are bugs in the port. Show their details.
    # With --data, show every output.
    for output, row in zip(outputs, rows):
        logic = row[4].split("/")[0] != "0" or row[5].split("/")[0] != "0"
        if args.data or logic:
            print(f"\n{output}")


if __name__ == "__main__":
    main()
