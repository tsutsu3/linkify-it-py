"""Measure how linkification time grows with the input.

Most suites double the input size on each row. With those suites, a time ratio
near 2x suggests linear growth and a ratio near 4x suggests quadratic growth.
The ``punycode`` suite adds labels to a single host candidate on each row.
Each time ratio compares the current row with the previous one.

Usage::

    python benchmark/bench_quadratic.py
    python benchmark/bench_quadratic.py --max-kb 64    # full advisory table
    python benchmark/bench_quadratic.py --suite render
    python benchmark/bench_quadratic.py --suite path --max-kb 48
    python benchmark/bench_quadratic.py --suite schema_path --max-kb 64
    python benchmark/bench_quadratic.py --suite fuzzy_host --max-kb 16
    python benchmark/bench_quadratic.py --suite punycode --max-labels 22
    python benchmark/bench_quadratic.py --suite custom_schema --max-kb 64
"""

import argparse
import platform
import re
import time
from collections.abc import Callable, Iterator

import linkify_it
from linkify_it import LinkifyConstructorOptions, LinkifyIt

try:
    import markdown_it
    from markdown_it import MarkdownIt
except ImportError:  # pragma: no cover - markdown-it-py is an extra
    markdown_it = None  # type: ignore[assignment]
    MarkdownIt = None  # type: ignore[assignment, misc]

# Signature shared by everything we time: LinkifyIt.match and
# MarkdownIt.render both take the payload and return a value we discard.
TimedCall = Callable[[str], object]

KB = 1024

# Timing the first call would fold in one-off ``re`` compilation, which is
# large enough at 4 KB to hide the growth curve. Warm up on a small payload.
WARMUP_KB = 1

# "a@b.com " repeated. Fuzzy email candidates drive the match() scan loop.
EMAIL_UNIT = "a@b.com "

# "mailto:" repeated. The ":" is a valid email-name char, so "mailto:mailto:..."
# chains into O(n) schema hits, each running the validator to the end of the tail.
MAILTO_UNIT = "mailto:"

# Each opener in "[({" separates the next fuzzy link and starts an unclosed path
# pair in the preceding one. Every match scans the remaining whitespace-free run
# for a closing delimiter that is not there.
PATH_PAIR_UNIT = "(example.com/"

# Same unclosed pairs, but each link has a schema, so every "http:" hit runs the
# http: validator over the rest of the text. Use "[" or "{" for the other pairs.
SCHEMA_PATH_PAIR_UNIT = "http://example.com/("

# One long http: link with a "://" every 20 chars. Each "://" hit runs the "//"
# validator, whose path scan reaches the end of the text before the hit is
# rejected for following a ":".
SCHEMA_PATH_UNIT = "http://example.com/a"

# Fuzzy host scans (GHSA-whwg-fj98-2r65).
FUZZY_HOST_UNIT = "a$a."

FUZZY_HOST_LONG_LABEL_UNIT = "a$" * 30 + "a."

# Include a valid link in the markdown-it-py benchmark.
FUZZY_HOST_SUFFIX = " x.com"

# Inputs for the Punycode host regression (upstream GHSA-x9jh-v8j6-qjhm).
PUNYCODE_LABEL = "xn--aa."
PUNYCODE_INPUT_SUFFIX = "xn--aa_ "

PUNYCODE_LINK_PREFIXES: dict[str, str] = {
    "fuzzy link": "",
    "HTTP URL": "http://",
    "protocol-relative URL": " //",
    "mailto link": "mailto:a@",
    "fuzzy email": "a@",
}
# The validator rejects each prefix immediately.
CUSTOM_SCHEMA_PREFIX_UNIT = "skype:-"

# Larger inputs make text-copying costs easier to measure.
PREFIX_SIZE_MULTIPLIER = 32

# The validator scans the remaining text before rejecting each prefix.
CUSTOM_SCHEMA_TAIL_SCAN_UNIT = "git:"

# Start above max_length (10,000 chars). Below it the bounded scan still reaches
# the end of the text, so those sizes stay quadratic even after the fix.
TAIL_SCAN_START_KB = 16

# Consumed by an inline rule first, so this payload should stay linear.
HTTP_UNIT = "http://example.com "

# Timings published in GHSA-8m2q-wq3r-6hq8, measured by the reporter through
# MarkdownIt("gfm-like").render() against linkify-it-py 2.1.0.
REPORTED_RENDER_SECONDS: dict[int, float] = {8: 1.07, 16: 3.90, 32: 15.5, 64: 62.0}

# Same advisory: the commonmark preset, with linkify off, on a 32 KB payload.
REPORTED_CONTROL_SECONDS = 0.013


def print_environment() -> None:
    print(f"python        : {platform.python_version()} ({platform.machine()})")
    print(f"linkify-it-py : {linkify_it.__version__}")
    print(f"              : {linkify_it.__file__}")
    if markdown_it is not None:
        print(f"markdown-it-py: {markdown_it.__version__}")
    print()


def repeat_to(unit: str, kb: int) -> str:
    """Build a payload of about ``kb`` kibibytes by repeating ``unit``."""
    return unit * (kb * KB // len(unit))


def measure(fn: TimedCall, text: str) -> float:
    """Return the wall-clock seconds ``fn(text)`` takes."""
    start = time.perf_counter()
    fn(text)
    return time.perf_counter() - start


def warm_up(fn: TimedCall, unit: str) -> None:
    """Prime ``re`` caches so the first timed size is not an outlier."""
    fn(repeat_to(unit, WARMUP_KB))


def doubling_sizes(max_kb: int, start_kb: int = 4) -> Iterator[int]:
    """Yield doubling kibibyte sizes up to and including ``max_kb``."""
    kb = start_kb
    while kb <= max_kb:
        yield kb
        kb *= 2


def eval(ratios: list[float]) -> str:
    """Classify growth from the per-doubling time ratios."""
    if not ratios:
        return "not enough data points"

    average = sum(ratios) / len(ratios)
    if average >= 3.0:
        return f"QUADRATIC: {average:.2f}x per doubling (quadratic is ~4x)"
    if average <= 2.5:
        return f"linear: {average:.2f}x per doubling (linear is ~2x)"
    return f"inconclusive: {average:.2f}x per doubling"


def run_scaling(
    title: str,
    unit: str,
    fn: TimedCall,
    max_kb: int,
    reported: dict[int, float] | None = None,
    start_kb: int = 4,
    suffix: str = "",
) -> None:
    """Time ``fn`` over doubling payload sizes and print a scaling table.

    ``suffix`` is appended once, after the repeated ``unit``.
    """
    print(f"=== {title} ===")
    print(f'payload: "{unit}" repeated' + (f', then "{suffix}"' if suffix else ""))
    print()

    header = f"{'size':>7} {'n (bytes)':>11} {'time':>12} {'t/n^2':>14} {'ratio':>8}"
    if reported:
        header += f" {'reported':>11}"
    print(header)

    warm_up(fn, unit)

    previous: float | None = None
    ratios: list[float] = []
    for kb in doubling_sizes(max_kb, start_kb):
        text = repeat_to(unit, kb) + suffix
        elapsed = measure(fn, text)
        n = len(text)

        if previous is None:
            ratio = "--"
        else:
            ratios.append(elapsed / previous)
            ratio = f"{ratios[-1]:.2f}x"
        previous = elapsed

        row = (
            f"{kb:>4} KB {n:>11} {elapsed:>10.3f} s "
            f"{elapsed / n**2 * 1e9:>11.3f}e-9 {ratio:>8}"
        )
        if reported:
            expected = reported.get(kb)
            row += f" {expected:>9.2f} s" if expected else f" {'-':>11}"
        print(row, flush=True)

    print(f"-> {eval(ratios)}")
    print()


def run_punycode_scaling(
    title: str, link_prefix: str, fn: TimedCall, max_labels: int
) -> None:
    """Time one host candidate per call as its Punycode label count grows."""
    first_label_count = 12
    label_count_step = 2

    print(f"=== {title} ===")
    print(f"{'repeated labels':>15} {'bytes':>11} {'time (ms)':>12} {'vs. prev.':>9}")

    fn(link_prefix + PUNYCODE_LABEL + PUNYCODE_INPUT_SUFFIX)  # Warm up regex caches.

    previous_elapsed: float | None = None
    ratios: list[float] = []
    for label_count in range(first_label_count, max_labels + 1, label_count_step):
        candidate = link_prefix + PUNYCODE_LABEL * label_count + PUNYCODE_INPUT_SUFFIX
        elapsed = measure(fn, candidate)

        if not previous_elapsed:
            ratio = "--"
        else:
            ratios.append(elapsed / previous_elapsed)
            ratio = f"{ratios[-1]:.2f}x"
        previous_elapsed = elapsed

        print(
            f"{label_count:>15} {len(candidate):>11} "
            f"{elapsed * 1000:>12.3f} {ratio:>9}",
            flush=True,
        )

    if ratios:
        mean_ratio = sum(ratios) / len(ratios)
        print(f"-> Mean time ratio is {mean_ratio:.2f}x per {label_count_step} labels")
    else:
        print("-> At least two timed rows are needed for a time ratio")
    print()


def require_markdown_it() -> bool:
    """Return ``True`` if markdown-it-py can linkify, else explain and skip."""
    if MarkdownIt is None:
        print(
            "(skipped: markdown-it-py is not installed -- pip install markdown-it-py)"
        )
        print()
        return False

    try:
        MarkdownIt("gfm-like").render("example.com")
    except AttributeError as error:
        # markdown-it-py calls APIs that this linkify-it-py version removed.
        print(f"(skipped: markdown-it-py does not support this linkify-it-py: {error})")
        print()
        return False

    return True


def suite_email(max_kb: int) -> None:
    linkify = LinkifyIt({"fuzzy_link": True})
    run_scaling(
        "fuzzy email scan loop, LinkifyIt.match() -- CVE-2026-48801",
        EMAIL_UNIT,
        linkify.match,
        max_kb,
    )


def suite_mailto(max_kb: int) -> None:
    linkify = LinkifyIt({"fuzzy_link": True})
    run_scaling(
        "mailto: validator scan loop, LinkifyIt.match() -- CVE-2026-59887",
        MAILTO_UNIT,
        linkify.match,
        max_kb,
    )


def suite_path(max_kb: int) -> None:
    linkify = LinkifyIt({"fuzzy_link": True})
    run_scaling(
        "unclosed parenthesis in fuzzy-link path, LinkifyIt.match()",
        PATH_PAIR_UNIT,
        linkify.match,
        max_kb,
        start_kb=6,
    )


def suite_schema_path(max_kb: int) -> None:
    linkify = LinkifyIt({"fuzzy_link": True})
    run_scaling(
        "unclosed parenthesis in schema-link path, LinkifyIt.match()",
        SCHEMA_PATH_PAIR_UNIT,
        linkify.match,
        max_kb,
    )
    run_scaling(
        '"//" validator on unseparated schema links, LinkifyIt.match()',
        SCHEMA_PATH_UNIT,
        linkify.match,
        max_kb,
    )


def suite_fuzzy_host(max_kb: int) -> None:
    linkify = LinkifyIt({"fuzzy_link": True})
    run_scaling(
        "symbol-separated fuzzy hosts, LinkifyIt.match()",
        FUZZY_HOST_UNIT,
        linkify.match,
        max_kb,
        suffix=FUZZY_HOST_SUFFIX,
    )
    run_scaling(
        "symbol-separated fuzzy hosts with long labels, LinkifyIt.match()",
        FUZZY_HOST_LONG_LABEL_UNIT,
        linkify.match,
        max_kb,
        suffix=FUZZY_HOST_SUFFIX,
    )

    if not require_markdown_it():
        return

    run_scaling(
        "symbol-separated fuzzy hosts, MarkdownIt('gfm-like').render()",
        FUZZY_HOST_UNIT,
        MarkdownIt("gfm-like").render,
        max_kb,
        suffix=FUZZY_HOST_SUFFIX,
    )


def suite_punycode(max_labels: int) -> None:
    linkify = LinkifyIt({"fuzzy_link": True})
    for link_type, link_prefix in PUNYCODE_LINK_PREFIXES.items():
        run_punycode_scaling(
            f"LinkifyIt.match() with Punycode ({link_type})",
            link_prefix,
            linkify.match,
            max_labels,
        )
    run_punycode_scaling(
        "LinkifyIt.test() with Punycode (fuzzy link)",
        "",
        linkify.test,
        max_labels,
    )


def regex_validator(pattern: re.Pattern[str]) -> Callable[[str, int, LinkifyIt], int]:
    """Return a validator that matches ``pattern`` at ``pos``."""

    def validate(text: str, pos: int, self: LinkifyIt) -> int:
        found = pattern.match(text, pos)
        return len(found.group(0)) if found else 0

    return validate


def suite_custom_schema(max_kb: int) -> None:
    """Time custom schemas with a regex validator function."""
    cases = [
        (
            "skype:",
            r"[a-z0-9.]+",
            CUSTOM_SCHEMA_PREFIX_UNIT,
            "repeated custom schema prefixes",
            PREFIX_SIZE_MULTIPLIER,
            4 * PREFIX_SIZE_MULTIPLIER,
        ),
        (
            "git:",
            r"\S+(?=\s)",
            CUSTOM_SCHEMA_TAIL_SCAN_UNIT,
            "custom schema tail scan",
            1,
            TAIL_SCAN_START_KB,
        ),
    ]
    for schema, pattern, unit, label, size_multiplier, start_kb in cases:
        validator = regex_validator(re.compile(pattern, flags=re.IGNORECASE))
        linkify = LinkifyIt({"fuzzy_link": True}).add(schema, {"validate": validator})
        run_scaling(
            f"{label}, LinkifyIt.match()",
            unit,
            linkify.match,
            max_kb * size_multiplier,
            start_kb=start_kb,
        )


def suite_render(max_kb: int) -> None:
    """Reproduce the advisory's own configuration, end to end."""
    if not require_markdown_it():
        return

    md = MarkdownIt("gfm-like")
    run_scaling(
        "MarkdownIt('gfm-like').render(), linkify on -- advisory configuration",
        EMAIL_UNIT,
        md.render,
        max_kb,
        reported=REPORTED_RENDER_SECONDS,
    )


def suite_controls(max_kb: int) -> None:
    """Show that linkify, not the gfm-like preset, is the trigger."""
    if not require_markdown_it():
        return

    print("=== controls ===")
    print()

    text = repeat_to(EMAIL_UNIT, max_kb)

    commonmark = MarkdownIt("commonmark")
    warm_up(commonmark.render, EMAIL_UNIT)
    baseline = measure(commonmark.render, text)
    print(
        f"{max_kb} KB email payload, commonmark (linkify off) : "
        f"{baseline:>9.4f} s   (reported {REPORTED_CONTROL_SECONDS:.3f} s"
        f" at 32 KB)"
    )

    gfm_off = MarkdownIt("gfm-like")
    gfm_off.options["linkify"] = False
    warm_up(gfm_off.render, EMAIL_UNIT)
    print(
        f"{max_kb} KB email payload, gfm-like, linkify=False  : "
        f"{measure(gfm_off.render, text):>9.4f} s"
    )

    gfm_on = MarkdownIt("gfm-like")
    warm_up(gfm_on.render, EMAIL_UNIT)
    on = measure(gfm_on.render, text)
    print(
        f"{max_kb} KB email payload, gfm-like, linkify=True   : "
        f"{on:>9.4f} s   ({on / baseline:.0f}x slower)"
    )
    print()

    run_scaling(
        "http:// payload -- consumed by an inline rule, expected to stay linear",
        HTTP_UNIT,
        gfm_on.render,
        max_kb,
    )


LABEL_COUNT_SUITES: dict[str, Callable[[int], None]] = {
    "punycode": suite_punycode,
}

SUITES: dict[str, Callable[[int], None]] = {
    "email": suite_email,
    "mailto": suite_mailto,
    "path": suite_path,
    "schema_path": suite_schema_path,
    "fuzzy_host": suite_fuzzy_host,
    "custom_schema": suite_custom_schema,
    "render": suite_render,
    "controls": suite_controls,
}


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--max-kb",
        type=int,
        default=32,
        help="largest payload size in KiB (default: 32; use 64 for the"
        " full advisory table, which takes about a minute)",
    )
    parser.add_argument(
        "--suite",
        choices=["all", *SUITES, *LABEL_COUNT_SUITES],
        default="all",
        help="which measurement to run (default: all)",
    )
    parser.add_argument(
        "--max-labels",
        type=int,
        default=20,
        help="maximum number of repeated labels for the punycode suite (default 20)",
    )
    args = parser.parse_args()

    print_environment()

    suite_names = (
        [*SUITES, *LABEL_COUNT_SUITES] if args.suite == "all" else [args.suite]
    )
    for suite_name in suite_names:
        if suite_name in LABEL_COUNT_SUITES:
            LABEL_COUNT_SUITES[suite_name](args.max_labels)
        else:
            SUITES[suite_name](args.max_kb)


if __name__ == "__main__":
    main()
