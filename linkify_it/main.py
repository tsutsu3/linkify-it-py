"""Linkifier, ported from linkify-it 6.1.2 ``src/linkifyit.ts``."""

import re
from collections.abc import Callable
from functools import partial
from typing import TypedDict, cast

from .rebuilder import REBuilder, REBuilderOptions


# =============================================================================
# Python only
# =============================================================================
# TODO: when Python 3.10 is dropped, merge into SchemaOpts with
# `normalize: NotRequired[...]` (typing.NotRequired, Python 3.11+).
class _SchemaOptsRequired(TypedDict):
    # Checks text after the schema prefix. Should return matched tail length on
    # success, or `0` on fail.
    validate: Callable[[str, int], int]


# linkify-it passes the linkifier to every schema callback as `self`. The port
# binds it to the built-in callbacks instead, so callbacks take only `(text,
# pos)` and `(match)`.
class _DefaultSchema(TypedDict):
    validate: Callable[["LinkifyIt", str, int], int]
    normalize: Callable[["LinkifyIt", "Match"], None]


def _bind(schema: "_DefaultSchema", linkify: "LinkifyIt") -> "_Schema":
    return {
        "validate": partial(schema["validate"], linkify),
        "normalize": partial(schema["normalize"], linkify),
    }


def _end(pos: int, linkify: "LinkifyIt") -> int:
    # Where linkify-it cuts the text in testSchemaAt. Matching up to here gives
    # the same result as matching the slice.
    return pos + linkify._opts["max_length"]


# The functions linkify-it writes inline in `web_schema` and `defaultSchemas`.
def _web_validate(linkify: "LinkifyIt", text: str, pos: int) -> int:
    # `y` in linkify-it: match at pos.
    m = linkify.re.get_http_validator().match(text, pos, _end(pos, linkify))
    return len(m.group(0)) if m else 0


def _relative_proto_validate(linkify: "LinkifyIt", text: str, pos: int) -> int:
    # Reject `://` & `///` before scanning the tail to avoid repeated scans.
    if pos >= 3 and (text[pos - 3] == ":" or text[pos - 3] == "/"):
        return 0

    m = linkify.re.get_relative_proto_validator().match(text, pos, _end(pos, linkify))
    return len(m.group(0)) if m else 0


def _mailto_validate(linkify: "LinkifyIt", text: str, pos: int) -> int:
    m = linkify.re.get_mailto_validator().match(text, pos, _end(pos, linkify))
    return len(m.group(0)) if m else 0


def _default_normalize(linkify: "LinkifyIt", match: "Match") -> None:
    linkify.normalize(match)


# Validators that stop at `_end` themselves, so test_schema_at does not slice
# the text for them.
_BUILTIN_VALIDATORS = (_web_validate, _relative_proto_validate, _mailto_validate)


def _is_builtin(validate: Callable[[str, int], int]) -> bool:
    return isinstance(validate, partial) and validate.func in _BUILTIN_VALIDATORS


# =============================================================================
# linkify-it 6.1.2 src/linkifyit.ts
# =============================================================================
#: Recognition options for schemaless links.
#:
#: - ``fuzzy_link`` - Recognize URLs without ``http(s)://`` prefix. Default ``False``.
#: - ``fuzzy_email`` - Recognize emails without ``mailto:`` prefix. Default ``True``.
#: - ``fuzzy_ip`` - Allow IPs in fuzzy links. Can conflict with some texts, like
#:   version numbers. Default ``False``.
#: - ``---`` - Terminate link with ``---`` if it is considered a long dash. Default
#:   ``False``.
#: - ``tlds`` - Allowed TLDs list for fuzzy links. Replaces the default list when
#:   set.
#: - ``url_auth`` - Recognize authentication data in URLs. Default ``False``.
#: - ``max_length`` - Maximum link length. Default ``10000``.
LinkifyOptions = TypedDict(
    "LinkifyOptions",
    {
        # Recognize URLs without `http(s)://` prefix. Default `False`.
        "fuzzy_link": bool,
        # Recognize emails without `mailto:` prefix. Default `True`.
        "fuzzy_email": bool,
        # Allow IPs in fuzzy links. Can conflict with some texts, like version
        # numbers. Default `False`.
        "fuzzy_ip": bool,
        # Terminate link with `---` if it is considered a long dash. Default `False`.
        "---": bool,
        # Allowed TLDs list for fuzzy links. Replaces the default list when set.
        "tlds": list[str],
        # Recognize authentication data in URLs. Default `False`.
        "url_auth": bool,
        # Maximum link length. Default `10000`.
        "max_length": int,
    },
    total=False,
)


# Codacy runs Pylint, which reports E0239 here.
# pylint: disable-next=inherit-non-class
class LinkifyConstructorOptions(LinkifyOptions, total=False):
    """Options of :class:`LinkifyIt`, with an optional custom ``rebuilder``."""

    # Custom regular expression builder.
    rebuilder: REBuilder


class SchemaOpts(_SchemaOptsRequired, total=False):
    """Custom schema definition.

    ``validate(text, pos)`` returns the length of the matched tail, or ``0`` if
    there is no match. See :meth:`LinkifyIt.add`.
    """

    # Optional function to normalize `text` and `url` of matched result, for
    # example for `@twitter` mentions.
    normalize: Callable[["Match"], None]


class _Schema(TypedDict):
    validate: Callable[[str, int], int]
    normalize: Callable[["Match"], None]


class _MatchCandidate:
    __slots__ = ("index", "last_index", "schema")

    def __init__(self, schema: str, index: int, last_index: int) -> None:
        self.schema = schema
        self.index = index
        self.last_index = last_index


_web_schema: _DefaultSchema = {
    "validate": _web_validate,
    "normalize": _default_normalize,
}


_default_schemas: dict[str, _DefaultSchema] = {
    "http:": _web_schema,
    "https:": _web_schema,
    "ftp:": _web_schema,
    "//": {
        "validate": _relative_proto_validate,
        "normalize": _default_normalize,
    },
    "mailto:": {
        "validate": _mailto_validate,
        "normalize": _default_normalize,
    },
}

# List of 2-character tlds (autogenerated by ./support/tlds_2char_gen.js)
_tlds_2ch = "a:cdefgilmnoqrstuwxz|b:abdefghijmnorstvwyz|c:acdfghiklmnoruvwxyz|d:ejkmoz|e:cegrstu|f:ijkmor|g:abdefghilmnpqrstuwy|h:kmnrtu|i:delmnoqrst|j:emop|k:eghimnprwyz|l:abcikrstuvy|m:acdeghklmnopqrstuvwxyz|n:acefgilopruz|o:m|p:aefghklmnrstwy|q:a|r:eosuw|s:abcdeghijklmnortuvxyz|t:cdfghjklmnortvwz|u:agksyz|v:aceginu|w:fs|y:et|z:amw"  # noqa: E501

# DON'T try to make PRs with changes. Extend TLDs with LinkifyIt.tlds() instead
_tlds_default = "biz|com|edu|gov|net|org|pro|web|xxx|aero|asia|coop|info|museum|name|shop|рф"  # noqa: E501


def _unpack_tlds() -> list[str]:
    result = _tlds_default.split("|")

    for item in _tlds_2ch.split("|"):
        sep = item.index(":")

        prefix = item[:sep]

        for suffix in item[sep + 1 :]:
            result.append(prefix + suffix)

    return result


_default_options: LinkifyOptions = {
    "fuzzy_link": False,
    "fuzzy_email": True,
    "fuzzy_ip": False,
    "---": False,
    "tlds": _unpack_tlds(),
    "url_auth": False,
    "max_length": 10000,
}


class Match:
    """Match result returned by :meth:`LinkifyIt.match` and
    :meth:`LinkifyIt.match_at_start`.

    Attributes:
        schema(str): Prefix (protocol) for matched string. Empty for fuzzy links.
        index(int): First position of matched string.
        last_index(int): Next position after matched string.
        raw(str): Matched string.
        text(str): Normalized text of matched string.
        url(str): Normalized URL of matched string.
    """

    def __init__(self, text: str, schema: str, index: int, last_index: int) -> None:
        raw = text[index:last_index]

        self.schema = schema.lower()
        self.index = index
        self.last_index = last_index
        self.raw = raw
        self.text = raw
        self.url = raw

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__module__}.{self.__class__.__name__}({self.__dict__!r})"
        )


class LinkifyIt:
    """Linkifier instance.

    Creates new linkifier instance.

    By default understands:

    - ``http(s)://...`` , ``ftp://...``, ``mailto:...`` & ``//...`` links
    - "fuzzy" emails (foo@bar.com).

    See :class:`LinkifyConstructorOptions` for available options.

    Args:
        options: Recognition options.

    Example::

        from linkify_it import LinkifyIt
        from linkify_it.tlds import TLDS

        linkify = (
            LinkifyIt({"fuzzy_link": True})
            .tlds(TLDS)  # Reload with full TLD list
            .tlds("onion", True)  # Add unofficial `.onion` domain
            .add("ftp:", None)  # Disable `ftp:` protocol
            .set({"fuzzy_ip": True})  # Enable IPs in fuzzy links
        )

        print(linkify.test("Site github.com!"))  # True
        print(linkify.match("Site github.com!"))
    """

    def __init__(self, options: LinkifyConstructorOptions | None = None) -> None:
        options = options or {}
        rebuilder = options.get("rebuilder")
        linkify_options = cast(
            LinkifyOptions,
            {k: v for k, v in options.items() if k != "rebuilder"},
        )

        self._opts: LinkifyOptions = {**_default_options, **linkify_options}

        self._schemas: dict[str, _Schema] = {
            name: _bind(schema, self) for name, schema in _default_schemas.items()
        }

        self.re: REBuilder = rebuilder or REBuilder()
        self.re.set(
            cast(
                REBuilderOptions,
                {**self._opts, "schema_names": list(self._schemas)},
            ),
        )

    def add(self, schema: str, definition: SchemaOpts | None = None) -> "LinkifyIt":
        """Add new rule definition.

        ``schema`` is a link prefix (usually, protocol name with ``:`` at the end,
        ``skype:`` for example). `linkify-it` makes sure that prefix is not
        preceded with alphanumeric char and symbols. Only whitespaces and
        punctuation allowed.

        ``definition`` is a rule to check tail after link prefix. To disable an
        existing rule, pass ``None``.

        ``validate(text, pos)`` gets a window of up to ``max_length`` characters
        before and after the end of the link prefix. ``pos`` is the index right
        after the prefix in that window.

        ``normalize(match)`` can change ``match.text`` and ``match.url``.

        Use a lower case ``schema``. The lookup uses ``str.lower()``.

        See `twitter mentions example
        <https://github.com/markdown-it/linkify-it/blob/master/examples/twitter.mjs>`_.

        Args:
            schema: Rule name (fixed pattern prefix). ``test()``, ``match()``
                and ``match_at_start()`` ignore a rule with an empty name.
            definition: Schema definition, or ``None`` to disable the rule.

        Returns:
            This instance.
        """
        # if not definition:
        # `{}` is false in Python but true in JavaScript.
        # Only None disables the rule.
        if definition is None:
            self._schemas.pop(schema, None)
        else:
            def_: _Schema = {
                "normalize": partial(_default_normalize, self),
                **definition,
            }
            self._schemas[schema] = def_

        self.re.set(
            cast(
                REBuilderOptions,
                {**self._opts, "schema_names": list(self._schemas)},
            ),
        )
        return self

    def set(self, options: LinkifyOptions | None = None) -> "LinkifyIt":
        """Set recognition options for links without schema.

        Keys not in ``options`` keep their values.

        Args:
            options: Recognition options.

        Returns:
            This instance.
        """
        self._opts = {**self._opts, **(options or {})}
        self.re.set(
            cast(
                REBuilderOptions,
                {**self._opts, "schema_names": list(self._schemas)},
            ),
        )
        return self

    def test(self, text: str) -> bool:
        """Searches linkifiable pattern and returns ``True`` on success or
        ``False`` on fail.

        Args:
            text: Text to scan.
        """
        if not len(text):
            return False

        # try to scan for link with schema - that's the most simple rule
        re_ = self.re.get_schema_search()
        last_index = 0
        while (m := re_.search(text, last_index)) is not None:
            last_index = m.end()
            if self.test_schema_at(text, m.group(2), last_index):
                return True

        if self._opts["fuzzy_link"] and self._schemas.get("http:"):
            # guess schemaless links
            if self._opts["fuzzy_ip"]:
                re_ = self.re.get_fuzzy_ipv4_search()
                if re_.search(text):
                    return True
            if self._find_fuzzy_link_host(text, 0):
                return True

        if self._opts["fuzzy_email"] and self._schemas.get("mailto:"):
            # guess schemaless emails
            if "@" in text:
                # We can't skip this check, because this cases are possible:
                # 192.168.1.1@gmail.com, my.in@example.com
                mail_host_re = self.re.get_fuzzy_mail_host_search()
                mail_name_re = self.re.get_mail_name_validator()
                last_index = 0

                while (m := mail_host_re.search(text, last_index)) is not None:
                    last_index = m.end()
                    name = text[max(0, m.start() - 65) : m.start()]
                    if mail_name_re.search(name):
                        return True

        return False

    def _find_fuzzy_link_host(self, text: str, pos: int) -> _MatchCandidate | None:
        re_ = self.re.get_tld_search()
        last_index = pos

        while (m := re_.search(text, last_index)) is not None:
            last_index = m.end()
            # Check the complete host, with 64 code points before the TLD.
            # Keep two code points before pos for a possible Unicode separator.
            start = max(0, pos - 2, m.start() - 64)
            # linkify-it moves `start` back here when it falls between the two
            # halves of a UTF-16 surrogate pair. A Python str holds code points,
            # so the window cannot start inside a character.
            host_re = (
                self.re.get_fuzzy_link_host_at_start_validator()
                if start == 0
                else self.re.get_fuzzy_link_host_validator()
            )
            host = host_re.search(text[start:last_index])
            if not host:
                continue

            index = last_index - len(host.group(1))
            if index < pos:
                continue

            # A permitted --- boundary can still be inside a longer valid host.
            if self._opts["---"] and text[last_index : last_index + 1] == "-":
                full_host = self.re.get_fuzzy_url_host().search(text, index)
                if full_host and len(full_host.group(0)) > len(host.group(1)):
                    continue

            return _MatchCandidate("", index, last_index)

        return None

    def test_schema_at(self, text: str, schema: str, pos: int) -> int:
        """Similar to :meth:`LinkifyIt.test` but checks only specific protocol
        tail exactly at given position. Returns length of found pattern (0 on
        fail).

        ``schema`` is case-insensitive. A custom ``validate`` can call it to
        reuse a built-in rule (see Example 4 in the README).

        Args:
            text: Text to scan.
            schema: Rule (schema) name.
            pos: Text offset to check from.
        """
        # If not supported schema check requested - terminate
        if not self._schemas.get(schema.lower()):
            return 0

        validate = self._schemas[schema.lower()]["validate"]

        # A slice is a copy in Python, so slicing for every prefix is quadratic
        # in the text length. Built-in validators stop at the same position
        # without a copy.
        if _is_builtin(validate):
            return validate(text, pos)

        # A custom validator gets a window of max_length characters on each
        # side of pos. Each copy has a fixed size, so the time stays linear.
        max_length = self._opts["max_length"]
        start = max(0, pos - max_length)
        return validate(text[start : pos + max_length], pos - start)

    def match(self, text: str) -> list[Match] | None:
        """Returns list of found link descriptions or ``None`` on fail. We
        strongly recommend to use :meth:`LinkifyIt.test` first, for best speed.

        Links are in text order and do not overlap. Positions count code points.

        Args:
            text: Text to scan.

        Example::

            linkify = LinkifyIt()
            links = linkify.match("See http://example.com and me@example.com")
            print([m.url for m in links or []])
            # => ['http://example.com', 'mailto:me@example.com']
        """
        result: list[Match] = []
        schema_re = self.re.get_schema_search()
        fuzzy_ip_re: re.Pattern[str] | None = None
        mail_host_re: re.Pattern[str] | None = None
        mail_name_re: re.Pattern[str] | None = None
        fuzzy_domain_candidate: _MatchCandidate | None = None
        fuzzy_ip_candidate: _MatchCandidate | None = None
        fuzzy_link_candidate: _MatchCandidate | None = None
        fuzzy_email_candidate: _MatchCandidate | None = None
        schema_prefix: _MatchCandidate | None = None
        schema_done = False
        fuzzy_domain_done = not self._opts["fuzzy_link"] or not self._schemas.get(
            "http:"
        )
        fuzzy_ip_done = fuzzy_domain_done or not self._opts["fuzzy_ip"]
        fuzzy_email_done = False
        pos = 0

        if not len(text):
            return None

        # `lastIndex` of the `g` regexps.
        schema_last_index = 0
        fuzzy_ip_last_index = 0
        mail_host_last_index = 0

        if not fuzzy_ip_done:
            fuzzy_ip_re = self.re.get_fuzzy_ipv4_search()

        if self._opts["fuzzy_email"] and self._schemas.get("mailto:"):
            mail_host_re = self.re.get_fuzzy_mail_host_search()
            mail_name_re = self.re.get_mail_name_validator()

        while True:
            scan_from = max(pos - 1, 0)

            if (
                mail_host_re
                and mail_name_re
                and not fuzzy_email_done
                and (not fuzzy_email_candidate or fuzzy_email_candidate.index < pos)
            ):
                if mail_host_last_index < scan_from:
                    mail_host_last_index = scan_from

                while True:
                    m = mail_host_re.search(text, mail_host_last_index)
                    if not m:
                        fuzzy_email_done = True
                        fuzzy_email_candidate = None
                        break
                    mail_host_last_index = m.end()

                    name = mail_name_re.search(text[max(0, m.start() - 65) : m.start()])
                    if not name:
                        continue

                    fuzzy_email_candidate = _MatchCandidate(
                        "mailto:",
                        m.start() - len(name.group(1)),
                        m.start() + len(m.group(0)),
                    )

                    if fuzzy_email_candidate.index >= pos:
                        break
                    if mail_host_last_index < scan_from:
                        mail_host_last_index = scan_from

            if (not fuzzy_domain_done or not fuzzy_ip_done) and (
                not fuzzy_link_candidate or fuzzy_link_candidate.index < pos
            ):
                if not fuzzy_domain_done and (
                    not fuzzy_domain_candidate or fuzzy_domain_candidate.index < pos
                ):
                    fuzzy_domain_candidate = self._find_fuzzy_link_host(text, pos)
                    if not fuzzy_domain_candidate:
                        fuzzy_domain_done = True

                if (
                    fuzzy_ip_re
                    and not fuzzy_ip_done
                    and (not fuzzy_ip_candidate or fuzzy_ip_candidate.index < pos)
                ):
                    if fuzzy_ip_last_index < pos - 2:
                        fuzzy_ip_last_index = pos - 2

                    while True:
                        m = fuzzy_ip_re.search(text, fuzzy_ip_last_index)
                        if not m:
                            fuzzy_ip_done = True
                            fuzzy_ip_candidate = None
                            break
                        fuzzy_ip_last_index = m.end()

                        fuzzy_ip_candidate = _MatchCandidate(
                            "",
                            fuzzy_ip_last_index - len(m.group(1)),
                            fuzzy_ip_last_index,
                        )

                        if fuzzy_ip_candidate.index >= pos:
                            break

                # Prefer IPv4 when both forms start at the same position.
                fuzzy_link_candidate = fuzzy_domain_candidate
                if fuzzy_ip_candidate and (
                    not fuzzy_link_candidate
                    or fuzzy_ip_candidate.index <= fuzzy_link_candidate.index
                ):
                    fuzzy_link_candidate = fuzzy_ip_candidate

            fuzzy_candidate = fuzzy_email_candidate
            if not fuzzy_candidate or (
                fuzzy_link_candidate
                and fuzzy_link_candidate.index < fuzzy_candidate.index
            ):
                fuzzy_candidate = fuzzy_link_candidate

            schema_candidate: _MatchCandidate | None = None

            if not schema_done:
                while True:
                    if not schema_prefix:
                        if schema_last_index < scan_from:
                            schema_last_index = scan_from

                        m = schema_re.search(text, schema_last_index)
                        if not m:
                            schema_done = True
                            break
                        schema_last_index = m.end()

                        schema_prefix = _MatchCandidate(
                            m.group(2),
                            m.start() + len(m.group(1)),
                            m.start() + len(m.group(0)),
                        )

                    if schema_prefix.index < pos:
                        schema_prefix = None
                        continue

                    if fuzzy_candidate and schema_prefix.index > fuzzy_candidate.index:
                        break

                    prefix = schema_prefix
                    schema_prefix = None

                    length = self.test_schema_at(text, prefix.schema, prefix.last_index)
                    if length:
                        schema_candidate = _MatchCandidate(
                            prefix.schema,
                            prefix.index,
                            prefix.last_index + length,
                        )
                        break

            candidate = schema_candidate
            if not candidate or (
                fuzzy_email_candidate
                and (
                    fuzzy_email_candidate.index < candidate.index
                    or (
                        fuzzy_email_candidate.index == candidate.index
                        and fuzzy_email_candidate.last_index > candidate.last_index
                    )
                )
            ):
                candidate = fuzzy_email_candidate

            # Read the fuzzy path only if no confirmed link starts earlier.
            # Otherwise another rule can discard it and cause repeated scans of the same tail.  # noqa: E501
            if fuzzy_link_candidate and (
                not candidate or fuzzy_link_candidate.index <= candidate.index
            ):
                path_re = self.re.get_path_validator()
                # `y` in linkify-it: match at the candidate end.
                path = path_re.match(text, fuzzy_link_candidate.last_index)
                fuzzy_link_candidate = _MatchCandidate(
                    "",
                    fuzzy_link_candidate.index,
                    path.end() if path else fuzzy_link_candidate.last_index,
                )

            if not candidate or (
                fuzzy_link_candidate
                and (
                    fuzzy_link_candidate.index < candidate.index
                    or (
                        fuzzy_link_candidate.index == candidate.index
                        and fuzzy_link_candidate.last_index > candidate.last_index
                    )
                )
            ):
                candidate = fuzzy_link_candidate

            if not candidate:
                break

            if candidate is fuzzy_email_candidate:
                fuzzy_email_candidate = None
            elif candidate is fuzzy_link_candidate:
                fuzzy_link_candidate = None

            match = Match(text, candidate.schema, candidate.index, candidate.last_index)
            if match.schema:
                self._schemas[match.schema]["normalize"](match)
            else:
                self.normalize(match)
            result.append(match)
            pos = candidate.last_index

        if len(result):
            return result

        return None

    def match_at_start(self, text: str) -> Match | None:
        """Returns fully-formed (not fuzzy) link if it starts at the beginning
        of the string, and ``None`` otherwise.

        Only links with a schema are checked. One space or punctuation character
        can come before the link.

        Args:
            text: Text to scan.
        """
        if not len(text):
            return None

        m = self.re.get_schema_at_start().search(text)
        if not m:
            return None

        length = self.test_schema_at(text, m.group(2), len(m.group(0)))
        if not length:
            return None

        match = Match(
            text,
            m.group(2),
            m.start() + len(m.group(1)),
            m.start() + len(m.group(0)) + length,
        )

        self._schemas[match.schema]["normalize"](match)
        return match

    def tlds(self, list_tlds: str | list[str], keep_old: bool = False) -> "LinkifyIt":
        """Load (or merge) new TLDs list. Those are used for fuzzy links (without
        prefix) to avoid false positives. By default this algorithm is used:

        - hostname with any 2-letter root zones are ok.
        - biz|com|edu|gov|net|org|pro|web|xxx|aero|asia|coop|info|museum|name|shop|рф
          are ok.
        - encoded (``xn--...``) root zones are ok.

        If list is replaced, then exact match for 2-chars root zones will be checked.

        Use ``linkify_it.tlds.TLDS`` for the full IANA list.

        Args:
            list_tlds: List of TLDs, or one TLD.
            keep_old: Merge with current list if ``True`` (``False`` by default).

        Returns:
            This instance.
        """
        list_tlds = list_tlds if isinstance(list_tlds, list) else [list_tlds]

        if not keep_old:
            self._opts["tlds"] = list_tlds
        else:
            self._opts["tlds"] = self._opts["tlds"] + list_tlds

        self.re.set(
            cast(
                REBuilderOptions,
                {**self._opts, "schema_names": list(self._schemas)},
            ),
        )
        return self

    def normalize(self, match: Match) -> None:
        """Default normalizer (if schema does not define its own).

        It adds ``http://`` to links without a schema and ``mailto:`` to emails
        without it.

        Args:
            match: Match to normalize.
        """
        # Do minimal possible changes by default. Need to collect feedback prior
        # to move forward https://github.com/markdown-it/linkify-it/issues/1

        if not match.schema:
            match.url = f"http://{match.url}"

        if match.schema == "mailto:" and not re.search(
            r"^mailto:", match.url, re.IGNORECASE | re.ASCII
        ):
            match.url = f"mailto:{match.url}"


def linkifyit(options: LinkifyConstructorOptions | None = None) -> LinkifyIt:
    """Shortcut for ``LinkifyIt(options)``."""
    return LinkifyIt(options)
