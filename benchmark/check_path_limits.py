"""Show LinkifyIt matches and MarkdownIt HTML around path-pair limits."""

import re

from linkify_it import LinkifyIt

try:
    from markdown_it import MarkdownIt
except ImportError as error:  # pragma: no cover - optional dependency
    raise SystemExit(
        "markdown-it-py is required: pip install markdown-it-py"
    ) from error

PAIR_LIMIT = 1000
QUOTE_LIMIT = 100
PREFIX = "https://example.com/"
DISPLAY_REPEATS = 3


def compact(text: str) -> str:
    """Replace long runs with a readable length marker."""
    return re.sub(r"a{20,}", lambda match: f"ax{len(match.group())}", text)


def show_case(title: str, text: str, linkify: LinkifyIt, md: MarkdownIt):
    """Print direct matches and the HTML produced by markdown-it-py."""
    matches = linkify.match(text) or []
    html = md.render(text).strip()

    print(f"--- {title} ---")
    print(f"input: {compact(text)!r}")
    print(f"LinkifyIt.match(): {len(matches)} match(es)")
    for index, match in enumerate(matches):
        print(
            f"  [{index}] span={match.index}:{match.last_index} "
            f"raw={compact(match.raw)!r} url={compact(match.url)!r}"
        )
    print(f"MarkdownIt HTML: {compact(html)}")
    print()
    return matches


def check_repeated_unclosed_pairs(linkify: LinkifyIt, md: MarkdownIt) -> None:
    """Each opener stays plain text while every ``a.com/`` is linked."""
    print("=== repeated unclosed path pairs ===")
    print()
    for opener in "[({":
        unit = opener + "a.com/"
        text = unit * DISPLAY_REPEATS
        matches = show_case(f"repeated {opener!r}", text, linkify, md)

        assert [match.raw for match in matches] == ["a.com/"] * DISPLAY_REPEATS


def check_bracket_limits(linkify: LinkifyIt, md: MarkdownIt) -> None:
    """Bracket contents up to 1000 characters are included in the URL."""
    print("=== bracket-pair limits ===")
    print()
    for opener, closer in (("[", "]"), ("(", ")"), ("{", "}")):
        accepted = PREFIX + opener + "a" * PAIR_LIMIT + closer
        too_long = PREFIX + opener + "a" * (PAIR_LIMIT + 1) + closer

        accepted_matches = show_case(
            f"{opener}{closer}: {PAIR_LIMIT} chars", accepted, linkify, md
        )
        assert accepted_matches[0].raw == accepted

        too_long_matches = show_case(
            f"{opener}{closer}: {PAIR_LIMIT + 1} chars", too_long, linkify, md
        )
        assert too_long_matches[0].raw == PREFIX


def check_quote_limits(linkify: LinkifyIt, md: MarkdownIt) -> None:
    """Quoted contents up to 100 characters are treated as a pair."""
    print("=== quote-pair limits ===")
    print()
    for quote in ('"', "'"):
        accepted = PREFIX + quote + "a" * QUOTE_LIMIT + quote
        too_long = PREFIX + quote + "a" * (QUOTE_LIMIT + 1) + quote

        accepted_matches = show_case(
            f"{quote}{quote}: {QUOTE_LIMIT} chars", accepted, linkify, md
        )
        assert accepted_matches[0].raw == accepted

        too_long_matches = show_case(
            f"{quote}{quote}: {QUOTE_LIMIT + 1} chars", too_long, linkify, md
        )
        if quote == "'":
            # An existing path rule permits an unpaired apostrophe before a
            # letter, so only the final quote is excluded.
            assert too_long_matches[0].raw == too_long[:-1]
        else:
            assert too_long_matches[0].raw == PREFIX


def main() -> None:
    linkify = LinkifyIt()
    md = MarkdownIt("gfm-like")

    print("Note: axN abbreviates N repeated 'a' characters.")
    print()
    check_repeated_unclosed_pairs(linkify, md)
    check_bracket_limits(linkify, md)
    check_quote_limits(linkify, md)
    print("All path-limit checks passed.")


if __name__ == "__main__":
    main()
