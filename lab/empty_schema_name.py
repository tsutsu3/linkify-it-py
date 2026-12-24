"""Compare a rule with an empty schema name with linkify-it 6.1.2.

The rule's validator accepts one character after every position. The port
never uses the rule. linkify-it uses it in test() and match_at_start(), and
its match() never returns.

Needs Node.js and `npm ci` in test/upstream. Run from the repository root:

    uv run python lab/empty_schema_name.py
"""

import json
import subprocess
from pathlib import Path
from typing import Any

from linkify_it import LinkifyIt

ROOT = Path(__file__).parent

METHODS = ["test", "match_at_start", "match"]
TEXT = "abc"
TIMEOUT_SECONDS = 5


def validate(text: str, pos: int) -> int:
    return 1


def run_port(method: str, text: str) -> Any:
    linkify = LinkifyIt().add("", {"validate": validate})

    if method == "test":
        return linkify.test(text)

    if method == "match_at_start":
        match = linkify.match_at_start(text)
        return match.raw if match else None

    matches = linkify.match(text)
    return [match.raw for match in matches] if matches else None


def run_upstream(method: str, text: str) -> Any:
    try:
        proc = subprocess.run(
            ["node", str(ROOT / "empty_schema_name.cjs"), method, text],
            capture_output=True,
            encoding="utf-8",
            check=True,
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return f"no result in {TIMEOUT_SECONDS} s"

    return json.loads(proc.stdout)


def main() -> None:
    print(f"add('', validate), text {TEXT!r}")
    print(f"{'method':16} {'linkify-it':24} port")
    for method in METHODS:
        upstream = run_upstream(method, TEXT)
        port = run_port(method, TEXT)
        print(f"{method:16} {json.dumps(upstream):24} {json.dumps(port)}")


if __name__ == "__main__":
    main()
