"""Record benchmark results for every supported Python version.

Runs ``bench_core.py`` (pytest-benchmark) and ``bench_quadratic.py`` from a
checkout of linkify-it-py with each Python version, one after another, and
writes the results to an output directory:

- ``bench_core-py3.X.json``: pytest-benchmark results.
- ``bench_quadratic-py3.X.txt``: ``bench_quadratic.py`` output.
- ``environment.txt``: machine, versions and commands.

Python versions and packages come from uv (``--managed-python``), so only uv
needs to be installed. The measured code is the checkout given by ``--source``.

Usage::
    python benchmark/record.py benchmark/results/v3.0.0
    python benchmark/record.py benchmark/results/v3.0.0 --label "3.0.0 (dev)"
"""

import argparse
import datetime
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zoneinfo import ZoneInfo

PYTHON_VERSIONS = ["3.10", "3.11", "3.12", "3.13", "3.14", "3.15"]

REPO_ROOT = Path(__file__).resolve().parent.parent

UV_RUN = ["uv", "run", "--no-project", "--managed-python"]

CORE_PACKAGES = ["pytest", "pytest-benchmark", "markdown-it-py"]

QUADRATIC_PACKAGES = ["markdown-it-py"]


def uv_run(version: str, packages: list[str]) -> list[str]:
    """Return the ``uv run`` prefix for ``version`` with ``packages``."""
    command = [*UV_RUN, "--python", version, "--with-editable", "."]
    for package in packages:
        command += ["--with", package]

    return command


def run(command: list[str], source: Path) -> str:
    """Run ``command`` in ``source`` and return its standard output."""
    result = subprocess.run(
        command, cwd=source, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout + result.stderr)
        raise SystemExit(f"failed ({result.returncode}): {' '.join(command)}")

    return result.stdout


def record_core(version: str, source: Path, output: Path) -> dict[str, object]:
    """Run ``bench_core.py`` and write its trimmed JSON. Return machine info."""
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "bench_core.json"
        run(
            [
                *uv_run(version, CORE_PACKAGES),
                "python",
                "-m",
                "pytest",
                "benchmark/bench_core.py",
                "-q",
                "-p",
                "no:cacheprovider",
                f"--benchmark-json={raw}",
            ],
            source,
        )
        # The sample paths include the location of the checkout.
        result = json.loads(raw.read_text().replace(f"{source}/", ""))

    machine_info: dict[str, object] = result["machine_info"]
    machine_info.pop("node", None)
    for benchmark in result["benchmarks"]:
        benchmark["stats"].pop("data", None)

    path = output / f"bench_core-py{version}.json"
    path.write_text(json.dumps(result, indent=2) + "\n")

    return machine_info


def record_quadratic(version: str, source: Path, output: Path) -> str:
    """Run ``bench_quadratic.py`` and write its output. Return the output."""
    text = run(
        [
            *uv_run(version, QUADRATIC_PACKAGES),
            "python",
            "benchmark/bench_quadratic.py",
        ],
        source,
    )
    text = text.replace(f"{source}/", "")

    path = output / f"bench_quadratic-py{version}.txt"
    path.write_text(text.rstrip("\n") + "\n")

    return text


def header_value(text: str, name: str) -> str:
    """Return a value from the environment header of ``bench_quadratic.py``."""
    for line in text.splitlines():
        key, _, value = line.partition(":")
        if key.strip() == name:
            return value.strip()

    return "unknown"


def cpu_name() -> str:
    """Return the CPU model name."""
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text().splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "model name":
                return value.strip()

    return platform.processor() or platform.machine()


def commit(source: Path) -> str:
    """Return the commit of ``source``, marked if the tree has changes."""
    sha = run(["git", "rev-parse", "HEAD"], source).strip()
    dirty = run(["git", "status", "--porcelain"], source).strip()

    return f"{sha} (with uncommitted changes)" if dirty else sha


def write_environment(
    output: Path,
    source: Path,
    pythons: list[str],
    linkify_version: str,
    markdown_it_version: str,
    label: str | None,
) -> None:
    """Write ``environment.txt``. ``label`` replaces ``linkify_version``."""
    lines = [
        f"linkify-it-py {label or linkify_version} (commit {commit(source)})",
        f"Measured: {datetime.datetime.now(ZoneInfo('Asia/Tokyo')).isoformat()}",
        "",
        f"CPU     : {cpu_name()}",
        f"OS      : {platform.system()} {platform.release()}",
        f"Python  : uv-managed CPython {', '.join(pythons)}",
        f"Packages: pytest-benchmark, markdown-it-py {markdown_it_version}",
        "",
        "Recorded with benchmark/record.py.",
        "",
        "bench_quadratic-*.txt: default options (--max-kb 32, all suites).",
    ]
    if label:
        lines.append(
            f"bench_quadratic-*.txt: the version in the header is __version__"
            f" ({linkify_version})."
        )
    (output / "environment.txt").write_text("\n".join(lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("output", type=Path, help="directory for the results")
    parser.add_argument(
        "--source",
        type=Path,
        default=REPO_ROOT,
        help="checkout to measure (default: this repository)",
    )
    parser.add_argument(
        "--python",
        nargs="+",
        default=PYTHON_VERSIONS,
        help=f"Python versions (default: {' '.join(PYTHON_VERSIONS)})",
    )
    parser.add_argument(
        "--label",
        help="linkify-it-py version for environment.txt (default: __version__)",
    )
    args = parser.parse_args()

    if shutil.which("uv") is None:
        raise SystemExit("uv is required: https://docs.astral.sh/uv/")

    source: Path = args.source.resolve()
    output: Path = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)

    pythons: list[str] = []
    quadratic = ""
    for version in args.python:
        print(f"Python {version}: bench_core.py", flush=True)
        machine_info = record_core(version, source, output)
        pythons.append(str(machine_info["python_version"]))

        print(f"Python {version}: bench_quadratic.py", flush=True)
        quadratic = record_quadratic(version, source, output)

    write_environment(
        output,
        source,
        pythons,
        header_value(quadratic, "linkify-it-py"),
        header_value(quadratic, "markdown-it-py"),
        args.label,
    )
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
