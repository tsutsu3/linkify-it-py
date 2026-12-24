"""Regexp builder, ported from linkify-it 6.1.2 ``src/rebuilder.ts``.

Each ``get_*`` method returns a compiled :class:`re.Pattern` and caches it in
``self.cache``. Patterns are put together from the ``.pattern`` of others, as
linkify-it does with ``.source``.

Differences forced by Python's :mod:`re`:

- JavaScript regexps without the ``u`` flag match ``\\d`` for ASCII only, so
  every pattern is compiled with :data:`re.ASCII`. This also turns off
  ignoring case for non-ASCII characters. Non-ASCII characters of TLDs and
  schema names are replaced with the characters JavaScript treats as the same.
- ``$`` also matches before a trailing newline in Python, so ``\\Z`` is used.
- The ``g`` and ``y`` flags have no counterpart: callers use
  ``pattern.search(text, pos)`` and ``pattern.match(text, pos)``.
"""

import re
from collections import defaultdict
from functools import cache
from typing import TypedDict

from ._ucre_data import SRC_ANY, SRC_CC, SRC_P, SRC_Z

# A JavaScript regexp without flags.
_FLAGS = re.ASCII
# A JavaScript regexp with the `i` flag.
_FLAGS_I = re.IGNORECASE | re.ASCII

# Matches nothing: the TLD alternative when no TLDs are set.
_NONE = r"\Z#none#\Z"


# def _unicode_case(src: str) -> str:
#     """Keep case folding for non-ASCII text under :data:`re.ASCII`."""
#     return src if src.isascii() else f"(?u:{src})"


def _canonicalize(c: str) -> str:
    """Canonicalize of a JavaScript regexp with `i` and without `u`."""
    upper = c.upper()
    # ß becomes SS. A character with no single upper case stays as it is.
    if len(upper) != 1:
        return c
    # A non-ASCII character never becomes the same as an ASCII one.
    if ord(c) >= 128 and ord(upper) < 128:
        return c
    return upper


@cache
def _same_case_chars() -> dict[str, str]:
    """Map each non-ASCII BMP character to the characters JavaScript treats as
    the same, when there is more than one."""
    groups: dict[str, list[str]] = defaultdict(list)
    for i in range(128, 0x10000):
        if 0xD800 <= i < 0xE000:
            continue
        c = chr(i)
        groups[_canonicalize(c)].append(c)

    table = {}
    for chars in groups.values():
        if len(chars) > 1:
            for c in chars:
                table[c] = "".join(chars)
    return table


def _js_ignore_case(src: str) -> str:
    """Ignore case for non-ASCII characters as a JavaScript regexp does with
    `i` and without `u`.

    :data:`re.ASCII` ignores case for ASCII only. Replace each non-ASCII
    character with the set of characters that JavaScript treats as the same,
    such as ``[Рр]`` for ``р``. Characters outside the BMP are kept, since
    JavaScript without `u` does not ignore their case.
    """
    if src.isascii():
        return src

    table = _same_case_chars()
    return "".join(f"[{table[c]}]" if c in table else c for c in src)


REBuilderOptions = TypedDict(
    "REBuilderOptions",
    {
        "---": bool,
        "fuzzy_ip": bool,
        "schema_names": list[str],
        "tlds": list[str],
        "url_auth": bool,
        "max_length": int,
    },
    total=False,
)


class REBuilder:
    """Builds the regexps of :class:`~linkify_it.LinkifyIt`."""

    def __init__(self, opts: REBuilderOptions | None = None) -> None:
        self.src_Any = SRC_ANY
        self.src_Cc = SRC_CC
        self.src_Z = SRC_Z
        self.src_P = SRC_P
        # \p{\Z\P\Cc\CF} (white spaces + control + format + punctuation)
        self.src_ZPCc = "|".join([self.src_Z, self.src_P, self.src_Cc])
        # \p{\Z\Cc} (white spaces + control)
        self.src_ZCc = "|".join([self.src_Z, self.src_Cc])
        self.cache: dict[str, re.Pattern[str]] = {}
        self.opts: REBuilderOptions = {
            "max_length": 10000,
            "url_auth": False,
            "schema_names": [],
        }

        self.opts = {**self.opts, **(opts or {})}

    def set(self, opts: REBuilderOptions | None = None) -> "REBuilder":
        self.opts = {**self.opts, **(opts or {})}

        self.cache = {}
        return self

    def escape_re(self, string: str) -> str:
        return re.sub(r"[.?*+^$[\]\\(){}|-]", r"\\\g<0>", string)

    def nested_pair_re(self, open: str, close: str, depth: int = 4) -> str:
        open_re = self.escape_re(open)
        close_re = self.escape_re(close)
        atom = f"(?:(?!{self.src_ZCc}|{open_re}|{close_re}).)"

        pair = f"{open_re}{atom}{{0,1000}}{close_re}"

        for _level in range(2, depth + 1):
            pair = f"{open_re}(?:{atom}|{pair}){{0,1000}}{close_re}"

        return pair

    # Partials

    def get_text_separators(self) -> re.Pattern[str]:
        # Experimental. List of chars, completely prohibited in links
        # because can separate it from other part of text
        if self.cache.get("text_separators") is None:
            self.cache["text_separators"] = re.compile(r"[><\uff5c]", _FLAGS)

        return self.cache["text_separators"]

    def get_pseudo_letter(self) -> re.Pattern[str]:
        if self.cache.get("src_pseudo_letter") is None:
            self.cache["src_pseudo_letter"] = re.compile(
                # All possible word characters (everything without punctuation, spaces & controls)  # noqa: E501
                # Defined via punctuation & spaces to save space
                # Should be something like \p{\L\N\S\M} (\w but without `_`)
                f"(?:(?!{self.get_text_separators().pattern}|{self.src_ZPCc})(?:{self.src_Any}))",  # noqa: E501
                _FLAGS,
            )

        return self.cache["src_pseudo_letter"]

    def get_ipv4_addr(self) -> re.Pattern[str]:
        if self.cache.get("src_ip4") is None:
            self.cache["src_ip4"] = re.compile(
                "(?:"
                "(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])[.]"
                "){3}"
                "(?:25[0-5]|2[0-4][0-9]|1[0-9]{2}|[1-9][0-9]|[0-9])",
                _FLAGS,
            )

        return self.cache["src_ip4"]

    def get_ipv6_addr(self) -> re.Pattern[str]:
        h16 = "[0-9A-Fa-f]{1,4}"
        ls32 = f"(?:(?:{h16}:{h16})|{self.get_ipv4_addr().pattern})"

        if self.cache.get("src_ip6_addr") is None:
            self.cache["src_ip6_addr"] = re.compile(
                "(?:"
                f"(?:{h16}:){{6}}{ls32}|"
                f"::(?:{h16}:){{5}}{ls32}|"
                f"(?:{h16})?::(?:{h16}:){{4}}{ls32}|"
                f"(?:(?:{h16}:){{0,1}}{h16})?::(?:{h16}:){{3}}{ls32}|"
                f"(?:(?:{h16}:){{0,2}}{h16})?::(?:{h16}:){{2}}{ls32}|"
                f"(?:(?:{h16}:){{0,3}}{h16})?::{h16}:{ls32}|"
                f"(?:(?:{h16}:){{0,4}}{h16})?::{ls32}|"
                f"(?:(?:{h16}:){{0,5}}{h16})?::{h16}|"
                f"(?:(?:{h16}:){{0,6}}{h16})?::"
                ")",
                _FLAGS,
            )

        return self.cache["src_ip6_addr"]

    def get_ipv6_url_host(self) -> re.Pattern[str]:
        if self.cache.get("src_ip6_host") is None:
            self.cache["src_ip6_host"] = re.compile(
                rf"\[{self.get_ipv6_addr().pattern}\]",
                _FLAGS,
            )

        return self.cache["src_ip6_host"]

    def get_ipv6_mail_host(self) -> re.Pattern[str]:
        if self.cache.get("src_ipv6_mail_host") is None:
            self.cache["src_ipv6_mail_host"] = re.compile(
                rf"\[IPv6:{self.get_ipv6_addr().pattern}\]",
                _FLAGS,
            )

        return self.cache["src_ipv6_mail_host"]

    def get_auth(self) -> re.Pattern[str]:
        if self.cache.get("src_auth") is None:
            self.cache["src_auth"] = re.compile(
                # Prohibit any of "@/[]()" in user/pass to avoid wrong domain fetch.
                # Length is capped to exclude possible rescans till the end and avoid O(n^2)  # noqa: E501
                # DoS. No standard limit, just take something reasonable.
                rf"(?:(?:(?!{self.src_ZCc}|[@/\[\]()]).){{1,50}}@)?",
                _FLAGS,
            )

        return self.cache["src_auth"]

    def get_port(self) -> re.Pattern[str]:
        if self.cache.get("src_port") is None:
            self.cache["src_port"] = re.compile(
                r"(?::(?:6(?:[0-4]\d{3}|5(?:[0-4]\d{2}|5(?:[0-2]\d|3[0-5])))|[1-5]?\d{1,4}))?",  # noqa: E501
                _FLAGS,
            )

        return self.cache["src_port"]

    def get_host_terminator(self) -> re.Pattern[str]:
        # Force greedy fetch, we should not stop earlier than host part is fully fetched.  # noqa: E501
        if self.cache.get("src_host_terminator") is None:
            self.cache["src_host_terminator"] = re.compile(
                rf"(?=\Z|{self.get_text_separators().pattern}|{self.src_ZPCc})"
                rf"(?!{'-(?!--)|' if self.opts.get('---') else '-|'}_|:\d|\.-|\.(?!\Z|{self.src_ZPCc}))",  # noqa: E501
                _FLAGS,
            )

        return self.cache["src_host_terminator"]

    def get_path_terminator(self) -> re.Pattern[str]:
        if self.cache.get("src_path_terminator") is None:
            self.cache["src_path_terminator"] = re.compile(
                f"{self.src_ZPCc}|{self.get_text_separators().pattern}",
                # f"{self.src_ZCc}|{self.get_text_separators().pattern}|[()[\]{{}}.,\"'?!\-;]"  # noqa: E501
                _FLAGS,
            )

        return self.cache["src_path_terminator"]

    def get_path(self) -> re.Pattern[str]:
        if self.cache.get("src_path") is None:
            self.cache["src_path"] = re.compile(
                "(?:"
                "[/?#]"
                "(?:"
                f"{self.nested_pair_re('[', ']')}|"
                f"{self.nested_pair_re('(', ')')}|"
                f"{self.nested_pair_re('{', '}')}|"
                rf'\"(?:(?!{self.src_ZCc}|["]).){{1,100}}\"|'
                rf"\'(?:(?!{self.src_ZCc}|[']).){{1,100}}\'|"
                # Allow unpaired apostrophes in `I'm_king`, `10'-x` and Odysee links like `words':0` (#109).  # noqa: E501
                rf"\'(?={self.get_pseudo_letter().pattern}|[-]|:[a-zA-Z0-9])|"
                # 1. google has many dots in "google search" links (#66, #81).
                # github has ... in commit range links,
                # Restrict to
                # - english
                # - percent-encoded
                # - parts of file path
                # - params separator
                # until more examples found.
                #
                # 2. Allow `..:XX` for Odysee links (optional `:`), #100
                # This may be narrowed down later via separate rule.
                r"\.{2,20}[:]?[a-zA-Z0-9%/&]|"
                rf"\.(?!{self.src_ZCc}|[.)]|\Z)|"
                + (
                    r"\-(?!--(?:[^-]|\Z))(?:-{0,19})|"  # `---` => long dash, terminate
                    if self.opts.get("---")
                    else r"\-{1,20}|"
                )
                # allow `,,,` in paths
                + rf",(?!{self.src_ZCc}|\Z)|"
                # allow `;` if not followed by space-like char
                rf";(?!{self.src_ZCc}|\Z)|"
                # allow `!!!` in paths, but not at the end
                rf"\!{{1,20}}(?!{self.src_ZCc}|[!]|\Z)|"
                rf"\?(?!{self.src_ZCc}|[?]|\Z)|" + self.get_path_extra().pattern
                # allowed punctuation chars in path.
                + r"[\\/:%@#&=_~*]|"
                # if no special rules matched, consume all chars except terminators.
                f"(?!{self.get_path_terminator().pattern})."
                f"){{1,{self.opts['max_length']}}}"
                r"|\/"
                ")?",
                _FLAGS,
            )

        return self.cache["src_path"]

    def get_mail_name(self) -> re.Pattern[str]:
        if self.cache.get("src_mail_name") is None:
            self.cache["src_mail_name"] = re.compile(
                # RFC 5321 dot-string only (no quoted-string), max 64 ASCII characters.
                "[-!#$%&'*+/=?^_`{|}~a-zA-Z0-9](?:[-!#$%&'*+/=?^_`{|}~a-zA-Z0-9]|[.](?=[-!#$%&'*+/=?^_`{|}~a-zA-Z0-9])){0,63}",  # noqa: E501
                _FLAGS,
            )

        return self.cache["src_mail_name"]

    def get_xn(self) -> re.Pattern[str]:
        if self.cache.get("src_xn") is None:
            self.cache["src_xn"] = re.compile(r"xn--[a-z0-9\-]{1,59}", _FLAGS)

        return self.cache["src_xn"]

    def get_tld(self) -> re.Pattern[str]:
        if self.cache.get("tld") is not None:
            return self.cache["tld"]

        # tlds_src = "|".join(
        #     _unicode_case(tld)
        #     for tld in sorted(set(self.opts.get("tlds") or []), reverse=True)
        # )
        tlds_src = "|".join(
            _js_ignore_case(tld)
            for tld in sorted(set(self.opts.get("tlds") or []), reverse=True)
        )

        self.cache["tld"] = re.compile(
            f"{tlds_src or _NONE}|{self.get_xn().pattern}",
            _FLAGS,
        )

        return self.cache["tld"]

    def get_domain_root(self) -> re.Pattern[str]:
        if self.cache.get("src_domain_root") is None:
            self.cache["src_domain_root"] = re.compile(
                # More to read about domain names
                # http://serverfault.com/questions/638260/
                # Allow letters & digits (http://test1)
                "(?:"
                + self.get_xn().pattern
                + "|"
                + f"{self.get_pseudo_letter().pattern}{{1,63}}"
                + ")",
                _FLAGS,
            )

        return self.cache["src_domain_root"]

    def get_domain(self) -> re.Pattern[str]:
        if self.cache.get("src_domain") is None:
            self.cache["src_domain"] = re.compile(
                # No separate `xn--` branch: the last one covers punycode labels,
                # and overlapping alternatives cause exponential backtracking.
                "(?:"
                f"(?:{self.get_pseudo_letter().pattern})"
                "|"
                f"(?:{self.get_pseudo_letter().pattern}(?:-|{self.get_pseudo_letter().pattern}){{0,61}}{self.get_pseudo_letter().pattern})"  # noqa: E501
                ")",
                _FLAGS,
            )

        return self.cache["src_domain"]

    # Host rules, depending on the type

    def get_url_host_port(self) -> re.Pattern[str]:
        if self.cache.get("url_host_port") is None:
            self.cache["url_host_port"] = re.compile(
                "(?:"
                # Don't need IP v4 check, because digits are already allowed
                # in normal domain names
                + self.get_ipv6_url_host().pattern
                + "|"
                + rf"(?:(?:(?:{self.get_domain().pattern})\.){{0,10}}{self.get_domain().pattern})"  # noqa: E501
                # _root
                + ")" + self.get_port().pattern + self.get_host_terminator().pattern,
                _FLAGS,
            )

        return self.cache["url_host_port"]

    def get_fuzzy_url_host(self) -> re.Pattern[str]:
        # - TLD as anchor
        # - No local domains
        if self.cache.get("fuzzy_url_host") is None:
            self.cache["fuzzy_url_host"] = re.compile(
                rf"(?:(?:{self.get_domain().pattern})\.){{1,10}}(?:{self.get_tld().pattern})"  # noqa: E501
                # No port in fuzzy links to reduce search
                + self.get_host_terminator().pattern,
                _FLAGS_I,
            )

        return self.cache["fuzzy_url_host"]

    def get_mail_host(self) -> re.Pattern[str]:
        # Similar to normal url host, but
        # - with different ipv6 format (and without port).
        # - with reduced max subdomains
        if self.cache.get("src_mail_host") is None:
            self.cache["src_mail_host"] = re.compile(
                "(?:"
                + self.get_ipv6_mail_host().pattern
                + "|"
                + rf"(?:(?:(?:{self.get_domain().pattern})\.){{0,4}}{self.get_domain().pattern})"  # noqa: E501
                + ")"
                + self.get_host_terminator().pattern,
                _FLAGS,
            )

        return self.cache["src_mail_host"]

    def get_fuzzy_mail_host(self) -> re.Pattern[str]:
        # Similar to normal mail host, but without local domains.
        if self.cache.get("src_fuzzy_mail_host") is None:
            self.cache["src_fuzzy_mail_host"] = re.compile(
                "(?:"
                + self.get_ipv6_mail_host().pattern
                + "|"
                + f"(?:(?:(?:{self.get_domain().pattern})[.]){{1,4}}{self.get_domain_root().pattern})"  # noqa: E501
                + ")"
                + self.get_host_terminator().pattern,
                _FLAGS,
            )

        return self.cache["src_fuzzy_mail_host"]

    # Hooks

    def get_path_extra(self) -> re.Pattern[str]:
        if self.cache.get("src_path_extra") is None:
            self.cache["src_path_extra"] = re.compile("", _FLAGS)

        return self.cache["src_path_extra"]

    # "Public" rules

    def get_fuzzy_mail_host_search(self) -> re.Pattern[str]:
        # `ig` in linkify-it: use search(text, pos).
        if self.cache.get("mail_fuzzy_host_search") is None:
            self.cache["mail_fuzzy_host_search"] = re.compile(
                f"@{self.get_fuzzy_mail_host().pattern}",
                _FLAGS_I,
            )

        return self.cache["mail_fuzzy_host_search"]

    def get_tld_search(self) -> re.Pattern[str]:
        # `ig` in linkify-it: use search(text, pos).
        if self.cache.get("tld_search") is None:
            self.cache["tld_search"] = re.compile(
                rf"\.(?:{self.get_tld().pattern})" + self.get_host_terminator().pattern,
                _FLAGS_I,
            )

        return self.cache["tld_search"]

    def get_fuzzy_ipv4_search(self) -> re.Pattern[str]:
        # `ig` in linkify-it: use search(text, pos).
        if self.cache.get("fuzzy_ipv4_search") is None:
            self.cache["fuzzy_ipv4_search"] = re.compile(
                rf"(?:^|(?![.:/\-_@])(?:[$+<=>^`|\uff5c]|{self.src_ZPCc}))"
                f"({self.get_ipv4_addr().pattern})"
                + self.get_host_terminator().pattern,
                _FLAGS_I,
            )

        return self.cache["fuzzy_ipv4_search"]

    def get_fuzzy_link_host_validator(self) -> re.Pattern[str]:
        if self.cache.get("fuzzy_link_host_validator") is None:
            self.cache["fuzzy_link_host_validator"] = re.compile(
                # Fuzzy links cannot follow .:/-_, @ or non-punctuation, but > is allowed.  # noqa: E501
                rf"(?![.:/\-_@])(?:[$+<=>^`|\uff5c]|{self.src_ZPCc})"
                rf"((?![$+<=>^`|\uff5c]){self.get_fuzzy_url_host().pattern})\Z",
                _FLAGS_I,
            )

        return self.cache["fuzzy_link_host_validator"]

    def get_fuzzy_link_host_at_start_validator(self) -> re.Pattern[str]:
        if self.cache.get("fuzzy_link_host_at_start_validator") is None:
            self.cache["fuzzy_link_host_at_start_validator"] = re.compile(
                # Only the start of the original text can substitute for a separator.
                rf"(?:^|(?![.:/\-_@])(?:[$+<=>^`|\uff5c]|{self.src_ZPCc}))"
                rf"((?![$+<=>^`|\uff5c]){self.get_fuzzy_url_host().pattern})\Z",
                _FLAGS_I,
            )

        return self.cache["fuzzy_link_host_at_start_validator"]

    def get_path_validator(self) -> re.Pattern[str]:
        # `iy` in linkify-it: use match(text, pos).
        if self.cache.get("path_validator") is None:
            self.cache["path_validator"] = re.compile(self.get_path().pattern, _FLAGS_I)

        return self.cache["path_validator"]

    def get_http_validator(self) -> re.Pattern[str]:
        # `iy` in linkify-it: use match(text, pos).
        if self.cache.get("http_validator") is None:
            self.cache["http_validator"] = re.compile(
                r"\/\/"
                + (self.get_auth().pattern if self.opts.get("url_auth") else "")
                + self.get_url_host_port().pattern
                + self.get_path().pattern,
                _FLAGS_I,
            )

        return self.cache["http_validator"]

    def get_relative_proto_validator(self) -> re.Pattern[str]:
        # `iy` in linkify-it: use match(text, pos).
        if self.cache.get("relative_proto_validator") is None:
            self.cache["relative_proto_validator"] = re.compile(
                (self.get_auth().pattern if self.opts.get("url_auth") else "")
                # Don't allow single-level domains, because of false positives like '//test'  # noqa: E501
                # with code comments.
                + f"(?:localhost|{self.get_ipv6_url_host().pattern}|(?:(?:{self.get_domain().pattern})[.]){{1,10}}{self.get_domain_root().pattern})"  # noqa: E501
                + self.get_port().pattern
                + self.get_host_terminator().pattern
                + self.get_path().pattern,
                _FLAGS_I,
            )

        return self.cache["relative_proto_validator"]

    def get_mail_name_validator(self) -> re.Pattern[str]:
        if self.cache.get("mail_name_validator") is None:
            self.cache["mail_name_validator"] = re.compile(
                rf'(?:^|{self.get_text_separators().pattern}|"|\(|{self.src_ZCc})'
                rf"({self.get_mail_name().pattern})\Z",
                _FLAGS,
            )

        return self.cache["mail_name_validator"]

    def get_mailto_validator(self) -> re.Pattern[str]:
        # `iy` in linkify-it: use match(text, pos).
        if self.cache.get("mailto_validator") is None:
            self.cache["mailto_validator"] = re.compile(
                f"{self.get_mail_name().pattern}@{self.get_mail_host().pattern}",
                _FLAGS_I,
            )

        return self.cache["mailto_validator"]

    def get_schema_names(self) -> re.Pattern[str]:
        if self.cache.get("schema_names") is None:
            # self.cache["schema_names"] = re.compile(
            #     "|".join(
            #         _unicode_case(self.escape_re(name))
            #         for name in self.opts.get("schema_names") or []
            #     ),
            #     _FLAGS,
            # )
            # Skip empty names. If no name is left, use _NONE as a dummy pattern
            # that never matches. An empty pattern would match everywhere and
            # make test() and match() loop forever.
            # A rule with an empty name is never used.
            schema_names = self.opts.get("schema_names") or []
            # names = [
            #     _unicode_case(self.escape_re(name)) for name in schema_names if name
            # ]
            names = [
                _js_ignore_case(self.escape_re(name)) for name in schema_names if name
            ]
            self.cache["schema_names"] = re.compile("|".join(names) or _NONE, _FLAGS)

        return self.cache["schema_names"]

    def get_schema_search(self) -> re.Pattern[str]:
        # `ig` in linkify-it: use search(text, pos).
        if self.cache.get("schema_search") is None:
            self.cache["schema_search"] = re.compile(
                rf"(^|(?!_)(?:[><\uff5c]|{self.src_ZPCc}))({self.get_schema_names().pattern})",  # noqa: E501
                _FLAGS_I,
            )

        return self.cache["schema_search"]

    def get_schema_at_start(self) -> re.Pattern[str]:
        if self.cache.get("schema_at_start") is None:
            self.cache["schema_at_start"] = re.compile(
                f"^{self.get_schema_search().pattern}",
                _FLAGS_I,
            )

        return self.cache["schema_at_start"]
