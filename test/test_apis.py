import re

import pytest

from linkify_it import LinkifyIt, REBuilder
from linkify_it.main import Match

# Port of linkify-it 6.1.2 test/api.test.mjs ("API").


def test_api_extend_tlds():
    linkifyit = LinkifyIt({"fuzzy_link": True})

    assert not linkifyit.test("google.myroot")

    linkifyit.tlds("myroot", True)

    assert linkifyit.test("google.myroot")
    assert not linkifyit.test("google.xyz")

    linkifyit.tlds(["xyz"])

    assert linkifyit.test("google.xyz")
    assert not linkifyit.test("google.myroot")


def test_api_add_rule_with_default_normalizer():
    def validate(text, pos):
        match = re.search(r"^\/\/[a-z]+", text[pos:])

        return len(match.group(0)) if match else 0

    linkifyit = LinkifyIt({"fuzzy_link": True}).add("my:", {"validate": validate})

    match = linkifyit.match("google.com. my:// my://asdf!")

    assert match[0].text == "google.com"
    assert match[1].text == "my://asdf"


def test_api_add_rule_with_normalizer():
    def validate(text, pos):
        match = re.search(r"^\/\/[a-z]+", text[pos:])

        return len(match.group(0)) if match else 0

    def normalize(m):
        m.text = re.sub(r"^my:\/\/", "", m.text).upper()
        m.url = m.url.upper()

    linkifyit = LinkifyIt({"fuzzy_link": True}).add(
        "my:", {"validate": validate, "normalize": normalize}
    )

    match = linkifyit.match("google.com. my:// my://asdf!")

    assert match[1].text == "ASDF"
    assert match[1].url == "MY://ASDF"


def test_api_disable_rule():
    linkifyit = LinkifyIt()

    assert linkifyit.test("http://google.com")
    assert linkifyit.test("foo@bar.com")
    linkifyit.add("http:", None)
    linkifyit.add("mailto:", None)
    assert not linkifyit.test("http://google.com")
    assert not linkifyit.test("foo@bar.com")


def test_api_at_position():
    linkifyit = LinkifyIt()

    assert linkifyit.test_schema_at("http://google.com", "http:", 5)
    assert linkifyit.test_schema_at("http://google.com", "HTTP:", 5)
    assert not linkifyit.test_schema_at("http://google.com", "http:", 6)

    assert not linkifyit.test_schema_at("http://google.com", "bad_schema:", 6)


def test_api_should_not_scan_relative_protocol_tails_after_invalid_prefixes():
    # linkify-it replaces the RegExp's `exec`. A Python `re.Pattern` is
    # read-only, so fail in the REBuilder getter that hands it out instead.
    class NoRelativeProtoScan(REBuilder):
        def get_relative_proto_validator(self):
            pytest.fail("Unexpected relative-protocol scan")

    linkifyit = LinkifyIt({"rebuilder": NoRelativeProtoScan()})

    assert linkifyit.test_schema_at("://a.bb/path", "//", 3) == 0
    assert linkifyit.test_schema_at("///a.bb/path", "//", 3) == 0


def test_api_correct_cache_value():
    linkifyit = LinkifyIt({"fuzzy_link": True})

    match = linkifyit.match(".com. http://google.com google.com ftp://google.com")

    assert match[0].text == "http://google.com"
    assert match[1].text == "google.com"
    assert match[2].text == "ftp://google.com"


def test_api_should_exclude_unicode_punctuation_from_domains():
    linkifyit = LinkifyIt()

    assert linkifyit.match("http://a.com𐄀b.com")[0].text == "http://a.com"


def test_api_normalize():
    linkifyit = LinkifyIt()

    m = linkifyit.match("mailto:foo@bar.com")[0]

    # assert m.text == "foo@bar.com"
    assert m.url == "mailto:foo@bar.com"

    m = linkifyit.match("foo@bar.com")[0]

    # assert m.text == "foo@bar.com"
    assert m.url == "mailto:foo@bar.com"


def test_api_twitter_rule():
    linkifyit = LinkifyIt()

    twitter = re.compile(f"([a-zA-Z0-9_]){{1,15}}(?!_)(?=\\Z|{linkifyit.re.src_ZPCc})")

    def validate(text, pos):
        match = twitter.match(text, pos)
        if not match:
            return 0

        if pos >= 2 and text[pos - 2] == "@":
            return 0

        return len(match.group(0))

    def normalize(m):
        m.url = "https://twitter.com/" + re.sub(r"^@", "", m.url)

    linkifyit.add("@", {"validate": validate, "normalize": normalize})

    assert linkifyit.match("hello, @gamajoba_!")[0].text == "@gamajoba_"
    assert linkifyit.match(":@givi")[0].text == "@givi"
    assert linkifyit.match(":@givi")[0].url == "https://twitter.com/givi"
    assert not linkifyit.test("@@invalid")


def test_api_set_option_fuzzy_link():
    linkifyit = LinkifyIt()

    assert not linkifyit.test("google.com.")

    linkifyit.set({"fuzzy_link": True})

    assert linkifyit.test("google.com.")
    assert linkifyit.match("google.com.")[0].text == "google.com"


def test_api_should_not_recognize_a_truncated_fuzzy_domain():
    linkifyit = LinkifyIt({"fuzzy_link": True})

    assert not linkifyit.test("a" * 80 + ".example.com")


def test_api_should_preserve_surrogate_pairs_at_the_fuzzy_window_boundary():
    # Does not happen in Python: strings have no surrogate pairs, so the
    # window cannot start between the two halves of U+10100.
    linkifyit = LinkifyIt({"fuzzy_link": True})
    host = "a" * 63 + ".com"

    match = linkifyit.match(f"𐄀{host}")
    assert match is not None
    assert match[0].text == host


def test_api_should_not_scan_fuzzy_paths_inside_earlier_links():
    class NoPathScan(REBuilder):
        def get_path_validator(self):
            pytest.fail("Unexpected fuzzy path scan")

    linkifyit = LinkifyIt(
        {"fuzzy_link": True, "fuzzy_ip": True, "rebuilder": NoPathScan()}
    )

    links = ["mailto:x+a.com/a@b.com", "mailto:x+1.2.3.4/a@b.com"]
    assert [m.text for m in linkifyit.match("/".join(links) + "/")] == links


def test_api_set_option_fuzzy_email():
    linkifyit = LinkifyIt({"fuzzy_email": False})

    assert not linkifyit.test("foo@bar.com.")

    linkifyit.set({"fuzzy_email": True})

    assert linkifyit.test("foo@bar.com.")
    assert linkifyit.match("foo@bar.com.")[0].text == "foo@bar.com"


def test_api_set_option_fuzzy_ip():
    linkifyit = LinkifyIt({"fuzzy_link": True})

    assert not linkifyit.test("1.1.1.1.")

    linkifyit.set({"fuzzy_ip": True})

    assert linkifyit.test("1.1.1.1.")
    assert linkifyit.match("1.1.1.1.")[0].text == "1.1.1.1"
    assert not linkifyit.test("1.2.3.400")


def test_api_should_not_hang_in_fuzzy_mode_with_sequences_of_astrals():
    linkifyit = LinkifyIt()

    linkifyit.set({"fuzzy_link": True})

    linkifyit.match(
        "😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡😡 .com"
    )


def test_api_should_accept_triple_minus_if_enabled():
    linkifyit = LinkifyIt()

    assert linkifyit.match("http://e.com/foo---bar")[0].text == "http://e.com/foo---bar"
    assert linkifyit.match("text@example.com---foo") is None

    linkifyit = LinkifyIt({"---": True})

    assert linkifyit.match("http://e.com/foo---bar")[0].text == "http://e.com/foo"
    assert linkifyit.match("text@example.com---foo")[0].text == "text@example.com"

    linkifyit.set({"fuzzy_link": True})
    assert linkifyit.match("abc.com---foo.org")[0].text == "abc.com---foo.org"

    linkifyit.set({"fuzzy_ip": True})
    assert [
        m.text for m in linkifyit.match("a+1.2.3.4---foo.com 1.2.3.4---foo.com")
    ] == [
        "a+1.2.3.4---foo.com",
        "1.2.3.4",
    ]


def test_api_should_find_a_match_at_the_start():
    linkifyit = LinkifyIt()

    linkifyit.set({"fuzzy_link": True})

    assert linkifyit.match_at_start("http://google.com 123").text == "http://google.com"
    assert not linkifyit.match_at_start("google.com 123")
    assert not linkifyit.match_at_start("  http://google.com 123")


def test_api_match_at_start_should_not_interfere_with_normal_match():
    linkifyit = LinkifyIt()

    str = "http://google.com http://google.com"
    assert linkifyit.match_at_start(str)
    assert len(linkifyit.match(str)) == 2

    str = "aaa http://google.com http://google.com"
    assert not linkifyit.match_at_start(str)
    assert len(linkifyit.match(str)) == 2


def test_api_should_not_match_incomplete_links():
    # regression test for https://github.com/markdown-it/markdown-it/issues/868
    linkifyit = LinkifyIt()

    assert not linkifyit.match_at_start("http://")
    assert not linkifyit.match_at_start("https://")


# =============================================================================
# Python-only tests.
# =============================================================================


def test_api_should_find_a_separator_at_the_fuzzy_window_boundary():
    # Python-only: window boundary in code points. The window starts at
    # U+10100 (punctuation), which must count as the separator.
    # refs: test_api_should_preserve_surrogate_pairs_at_the_fuzzy_window_boundary
    linkifyit = LinkifyIt({"fuzzy_link": True})
    host = "a" * 63 + ".com"

    match = linkifyit.match(f"x𐄀{host}")
    assert match is not None
    assert match[0].text == host


def test_match_class():
    match = Match("", "", -1, -1)
    assert (
        match.__repr__()
        == "linkify_it.main.Match({'schema': '', 'index': -1, 'last_index': -1, 'raw': '', 'text': '', 'url': ''})"  # noqa: E501
    )


def test_api_blank_test_match_at_the_start():
    linkifyit = LinkifyIt()

    assert not linkifyit.match_at_start("")


# issue #25. Schema key containing - not producing matches
@pytest.mark.parametrize(
    "escape_str",
    [".", "?", "*", "+", "^", "$", "[", "]", "\\", "(", ")", "{", "}", "|", "-"],
)
def test_api_add_rule_with_escape_re_string(escape_str):
    def validate(text, pos):
        return 6 if text.startswith("//test", pos) else 0

    linkifyit = LinkifyIt()

    linkifyit.add(f"foo{escape_str}bar:", {"validate": validate})
    assert linkifyit.test(f"Check foo{escape_str}bar://test")


def test_api_tlds_does_not_change_the_given_list():
    my_tlds = ["myroot"]
    linkifyit = LinkifyIt()

    linkifyit.tlds(my_tlds)
    linkifyit.tlds("foo", True)

    assert my_tlds == ["myroot"]


# linkify-it loops forever here. The schema search matches an empty string at the
# start of the text. The next search then starts from the same position.
@pytest.mark.parametrize("method_name", ["match", "test"])
@pytest.mark.timeout(10)
def test_api_disable_all_rules(method_name):
    linkifyit = LinkifyIt({"fuzzy_link": True})
    for schema in ["http:", "https:", "ftp:", "//", "mailto:"]:
        linkifyit.add(schema, None)

    assert not getattr(linkifyit, method_name)("http://a.com b.com c@d.com")


@pytest.mark.parametrize(
    "text,expected",
    [
        # No links
        ("no links", []),
        # Starts with a link
        ("http://a.com //b.com c@d.com", ["http://a.com", "//b.com", "c@d.com"]),
        # A link after other text
        ("test http://a.com", ["http://a.com"]),
    ],
)
@pytest.mark.timeout(10)
def test_api_add_rule_with_empty_name(text, expected):
    def validate(text, pos):
        return 0

    linkifyit = LinkifyIt().add("", {"validate": validate})

    assert linkifyit.test(text) is bool(expected)
    assert [match.raw for match in linkifyit.match(text) or []] == expected


# A rule with an empty name gives no links, even if its validator accepts everything.
# linkify-it differs here. test() and match_at_start() find "a" in "abc", and
# match() never returns.
@pytest.mark.timeout(10)
def test_api_add_rule_with_empty_name_is_never_used():
    def validate(text, pos):
        return 1

    linkifyit = LinkifyIt().add("", {"validate": validate})

    assert not linkifyit.test("abc")
    assert linkifyit.match("abc") is None
    assert linkifyit.match_at_start("abc") is None


@pytest.mark.parametrize(
    "names,expected",
    [
        (["http:", "//"], "http:|//"),
        # Special characters are escaped
        (["foo.bar:"], r"foo\.bar:"),
        # Empty names are skipped
        (["http:", "", "//"], "http:|//"),
    ],
)
def test_api_rebuilder_schema_names(names, expected):
    rebuilder = REBuilder({"schema_names": names})

    assert rebuilder.get_schema_names().pattern == expected


@pytest.mark.parametrize("names", [[], [""]])
@pytest.mark.parametrize("text", ["", "hello", "http://a.com", "#none#"])
def test_api_rebuilder_without_schema_names(names, text):
    rebuilder = REBuilder({"schema_names": names})

    assert rebuilder.get_schema_names().search(text) is None
    assert rebuilder.get_schema_search().search(text) is None


@pytest.mark.parametrize(
    "text,expected",
    [
        # At the start of the text
        ("http://a.com", ("", "http:")),
        # After a separator
        ("see http://a.com", (" ", "http:")),
        ("(http://a.com)", ("(", "http:")),
        ("<http://a.com>", ("<", "http:")),
        # Case is ignored
        ("HTTP://a.com", ("", "HTTP:")),
        # The tail is not checked
        ("http: hello", ("", "http:")),
    ],
)
def test_api_rebuilder_schema_search(text, expected):
    rebuilder = REBuilder({"schema_names": ["http:"]})

    match = rebuilder.get_schema_search().search(text)

    assert match.groups() == expected


@pytest.mark.parametrize(
    "text",
    [
        # Inside a word
        "xhttp://a.com",
        # `_` is not a separator
        "_http://a.com",
        # No schema name
        "hello",
    ],
)
def test_api_rebuilder_schema_search_not_found(text):
    rebuilder = REBuilder({"schema_names": ["http:"]})

    assert rebuilder.get_schema_search().search(text) is None


def test_api_add_empty_definition():
    linkifyit = LinkifyIt().add("http:", {})

    # test_schema_at raise `KeyError: 'validate'`
    # E     validate = self._schemas[schema.lower()]["validate"]
    with pytest.raises(KeyError, match="validate"):
        linkifyit.test("http://a.com")


# The match windows are slices, as in linkify-it 6.1.2.
# `^` in a custom pattern matches at the start of the window.
class LongMailNames(REBuilder):
    def get_mail_name(self):
        if self.cache.get("src_mail_name") is None:
            self.cache["src_mail_name"] = re.compile("[a-z]{1,100}", re.ASCII)

        return self.cache["src_mail_name"]


class HostAtWindowStart(REBuilder):
    def get_fuzzy_link_host_validator(self):
        if self.cache.get("fuzzy_link_host_validator") is None:
            self.cache["fuzzy_link_host_validator"] = re.compile(
                rf"^({self.get_fuzzy_url_host().pattern})\Z", re.IGNORECASE | re.ASCII
            )

        return self.cache["fuzzy_link_host_validator"]


def test_api_rebuilder_mail_name_at_window_start():
    # The name window holds the 65 characters before "@".
    name = "a" * 65
    text = f"notlink{name}@example.com"
    linkifyit = LinkifyIt({"rebuilder": LongMailNames()})

    assert linkifyit.test(text)
    assert [m.text for m in linkifyit.match(text)] == [f"{name}@example.com"]


def test_api_rebuilder_fuzzy_host_at_window_start():
    # The host window starts 64 characters before the TLD, after "--".
    host = "a" * 30 + "." + "a" * 33 + ".com"
    text = f"notlink{host}"
    linkifyit = LinkifyIt({"fuzzy_link": True, "rebuilder": HostAtWindowStart()})

    assert linkifyit.test(text)
    assert [m.text for m in linkifyit.match(text)] == [host]
