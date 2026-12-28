# linkify-it-py

[![CI](https://github.com/tsutsu3/linkify-it-py/actions/workflows/github-ci.yml/badge.svg)](https://github.com/tsutsu3/linkify-it-py/actions/workflows/github-ci.yml)
[![pypi](https://img.shields.io/pypi/v/linkify-it-py)](https://pypi.org/project/linkify-it-py/)
[![Anaconda-Server Badge](https://anaconda.org/conda-forge/linkify-it-py/badges/version.svg)](https://anaconda.org/conda-forge/linkify-it-py)
[![Documentation Status](https://readthedocs.org/projects/linkify-it-py/badge/?version=latest)](https://linkify-it-py.readthedocs.io/en/latest/?badge=latest)
[![codecov](https://codecov.io/gh/tsutsu3/linkify-it-py/branch/main/graph/badge.svg)](https://codecov.io/gh/tsutsu3/linkify-it-py)

This is Python port of [linkify-it](https://github.com/markdown-it/linkify-it).

> Links recognition library with FULL unicode support.
> Focused on high quality link patterns detection in plain text.

__[Demo](https://linkify-it-py-demo.vercel.app/)__

__[Javascript Demo](http://markdown-it.github.io/linkify-it/)__

Why it's awesome:

- Full unicode support, _with astral characters_!
- International domains support.
- Allows rules extension & custom normalizers.

## Python Version Support

Tested on Python 3.10–3.15. The primary version for code coverage follows the latest
[security phase](https://devguide.python.org/versions/) release (currently __3.13__).

## Install

```bash
pip install linkify-it-py
```

or

```bash
conda install -c conda-forge linkify-it-py
```

To upgrade from v2, see the [migration guide](https://linkify-it-py.readthedocs.io/en/latest/migration.html).

## Usage examples

### Example 1. Simple use

```python
from linkify_it import LinkifyIt


linkify = LinkifyIt({"fuzzy_link": True})

print(linkify.test("Site github.com!"))
# => True

print(linkify.match("Site github.com!"))
# => [linkify_it.main.Match({
#         'schema': '',
#         'index': 5,
#         'last_index': 15,
#         'raw': 'github.com',
#         'text': 'github.com',
#         'url': 'http://github.com'
#     })]
```

### Example 2. With options

```python
from linkify_it import LinkifyIt
from linkify_it.tlds import TLDS


linkify = (
    LinkifyIt({"fuzzy_link": True})
    .tlds(TLDS)               # Reload with full tlds list
    .tlds("onion", True)      # Add unofficial `.onion` domain
    .add("ftp:", None)        # Disable `ftp:` protocol
    .set({"fuzzy_ip": True})  # Enable IPs in fuzzy links (without schema)
)

print(linkify.test("Site tamanegi.onion!"))
# => True

print(linkify.match("Site tamanegi.onion!"))
# => [linkify_it.main.Match({
#         'schema': '',
#         'index': 5,
#         'last_index': 19,
#         'raw': 'tamanegi.onion',
#         'text': 'tamanegi.onion',
#         'url': 'http://tamanegi.onion'
#     })]
```

### Example 3. Add twitter mentions handler

```python
import re

from linkify_it import LinkifyIt


linkify = LinkifyIt()

twitter = re.compile(f"([a-zA-Z0-9_]){{1,15}}(?!_)(?=\\Z|{linkify.re.src_ZPCc})")


def validate(text, pos):
    match = twitter.match(text, pos)
    if not match:
        return 0

    # Linkifier allows punctuation chars before prefix,
    # but we additionally disable `@` (`@@mention` is invalid).
    if pos >= 2 and text[pos - 2] == "@":
        return 0

    return len(match.group(0))


def normalize(match):
    match.url = "https://twitter.com/" + re.sub(r"^@", "", match.url)


linkify.add("@", {"validate": validate, "normalize": normalize})

print(linkify.match("hello, @tsutsu3!"))
# => [linkify_it.main.Match({
#         'schema': '@',
#         'index': 7,
#         'last_index': 15,
#         'raw': '@tsutsu3',
#         'text': '@tsutsu3',
#         'url': 'https://twitter.com/tsutsu3'
#     })]
```

### Example 4. Reuse a built-in rule

Schema functions are not given the linkify object.
Use the variable that holds it, as a closure.

```python
from linkify_it import LinkifyIt


linkify = LinkifyIt()


def validate(text, pos):
    # Accept the same tail as `http:`. `linkify` comes from the enclosing scope.
    return linkify.test_schema_at(text, "http:", pos)


linkify.add("git:", {"validate": validate})

print(linkify.match("Clone git://github.com/tsutsu3/linkify-it-py.git"))
# => [linkify_it.main.Match({
#         'schema': 'git:',
#         'index': 6,
#         'last_index': 48,
#         'raw': 'git://github.com/tsutsu3/linkify-it-py.git',
#         'text': 'git://github.com/tsutsu3/linkify-it-py.git',
#         'url': 'git://github.com/tsutsu3/linkify-it-py.git'
#     })]
```

### Example 5. CJK paired brackets in URL paths

```python
import re

from linkify_it import LinkifyIt, REBuilder


class CJKPairedBrackets(REBuilder):
    def get_path_extra(self):
        if not self.cache.get("src_path_extra"):
            self.cache["src_path_extra"] = re.compile(
                f"\\（(?:(?!{self.src_ZCc}|[）]).){{0,100}}\\）|"
                f"\\《(?:(?!{self.src_ZCc}|[》]).){{0,100}}\\》|"
            )

        return self.cache["src_path_extra"]


linkify = LinkifyIt({"rebuilder": CJKPairedBrackets()})

print(linkify.match("https://zh.wikipedia.org/wiki/（你让我）神魂颠倒")[0].text)
# => https://zh.wikipedia.org/wiki/（你让我）神魂颠倒
```

### Example 6. Increased nested scopes depth

```python
from linkify_it import LinkifyIt, REBuilder


class DeeperScopes(REBuilder):
    def nested_pair_re(self, open, close, depth=8):
        return super().nested_pair_re(open, close, depth)


linkify = LinkifyIt({"rebuilder": DeeperScopes()})

sample = "https://latex.codecogs.com/svg.latex?x=\\sqrt{\\sqrt{\\sqrt{\\sqrt{\\sqrt{x}}}}}"

print(linkify.match(sample)[0].text)
# => https://latex.codecogs.com/svg.latex?x=\sqrt{\sqrt{\sqrt{\sqrt{\sqrt{x}}}}}
```

## Differences from linkify-it v6

`linkify-it-py v3` follows `linkify-it v6`, except for differences in string and regex semantics, changes to avoid quadratic time, and fixes for infinite loops.

### Text with characters outside the BMP

Python counts code points, and JavaScript counts UTF-16 code units. This matters only for characters outside the BMP, such as emoji.

| Area | linkify-it | linkify-it-py |
| --- | --- | --- |
| Match positions | UTF-16 code units (`😀 example.com` starts at 3) | Code points (starts at 2) |
| Length limits (`max_length` and others) | UTF-16 code units | Code points. An emoji counts as 1, not 2 |

### Custom schemas and TLDs

Only with `.add()` or `.tlds()`.

| Area | linkify-it | linkify-it-py |
| --- | --- | --- |
| Callback arguments | `validate(text, pos, self)`, `normalize(match, self)` | `validate(text, pos)`, `normalize(match)`. Use a closure for `self` |
| Text passed to `validate` | `text.slice(0, pos + maxLength)` | Up to `max_length` characters before and after `pos`, to avoid quadratic time. `pos` is an index into it |
| A callback that calls `.test()` or `.match()` of the same instance | Can miss later links, since the regexps share `lastIndex` | Misses no links |
| Case-insensitive non-ASCII TLDs and schema names | `ß` and `ẞ`, `ſ` and `s`, `K` (Kelvin sign) and `k`, `ı` and `I` differ | These pairs match. No IANA TLD has them |
| Empty schema name, `.add("", definition)` | .match() loops forever | Ignored, so no loop |
| All schemas removed | `.test()` and `.match()` loop forever | No links |

### Custom `REBuilder`

Only with a `REBuilder` subclass that changes `get_fuzzy_url_host()`.

| Area | linkify-it 6.1.2 | linkify-it-py |
| --- | --- | --- |
| Full host check with `---` | Searches `text.slice(index)` | Searches `text` from `index`, to avoid quadratic time. `^` and lookbehinds see the text before `index` |

## API

[API documentation](https://linkify-it-py.readthedocs.io/en/latest/)

### LinkifyIt(options=None)

Creates new linkifier instance.

By default understands:

- `http(s)://...` , `ftp://...`, `mailto:...` & `//...` links
- "fuzzy" emails (foo@bar.com).

`options`:

- __fuzzy_link__ - recognize URL-s without `http(s)://` head. Default `False`.
- __fuzzy_ip__ - allow IPs in fuzzy links above. Can conflict with some texts
  like version numbers. Default `False`.
- __fuzzy_email__ - recognize emails without `mailto:` prefix. Default `True`.
- __tlds__ - allowed TLDs list for fuzzy links. Replaces the default list
  when set.
- __---__ - set `True` to terminate link with `---` (if it's considered as long dash).
  Default `False`.
- __rebuilder__ - custom `REBuilder` instance for patched regex fragments.
- __url_auth__ - recognize authentication data in URLs. Default `False`.
- __max_length__ - maximum link length. Default `10000`.

`linkifyit(options=None)` is a shortcut for `LinkifyIt(options)`.

### .test(text)

Searches linkifiable pattern and returns `True` on success or `False` on fail.

### .test_schema_at(text, schema, pos)

Similar to `.test()` but checks only specific protocol tail exactly at given
position. Returns length of found pattern (0 on fail).

### .match(text)

Returns `list` of found link matches or `None` if nothing found.

Each match has:

- __schema__ - link schema, can be empty for fuzzy links, or `//` for
  protocol-neutral links.
- __index__ - offset of matched text
- __last_index__ - index of next char after match end
- __raw__ - matched text
- __text__ - normalized text
- __url__ - link, generated from matched text

### .match_at_start(text)

Checks if a match exists at the start of the string. Returns `Match`
(see docs for `match(text)`) or `None` if no URL is at the start.
Doesn't work with fuzzy links.

### .tlds(list_tlds, keep_old=False)

Load (or merge) new tlds list. Those are needed for fuzzy links (without schema)
to avoid false positives. By default:

- 2-letter root zones are ok.
- biz|com|edu|gov|net|org|pro|web|xxx|aero|asia|coop|info|museum|name|shop|рф are ok.
- encoded (`xn--...`) root zones are ok.

If that's not enough, you can reload defaults with more detailed zones list.

### .add(schema, definition)

Add a new schema to the schemas object.

`schema` is a link prefix (usually, protocol name with `:` at the end, `skype:`
for example). `linkify-it-py` makes sure that prefix is not preceded with
alphanumeric char.

`definition` is a rule to check tail after link prefix:

- _dict_
  - _validate_ - validator function which, given arguments _text_ and _pos_,
    returns the length of a match in _text_ starting at index _pos_.
    _pos_ is the index right after the link prefix.
    _text_ is a window of up to `max_length` characters before and after the
    end of the link prefix, and _pos_ is an index into it.
  - _normalize_ - optional function to normalize text & url of matched result
    (for example, for twitter mentions). Given argument _match_.

  Unlike linkify-it, the linkify object is not passed to these functions.
  Use the variable that holds it, as a closure, if they need it (see Example 4).

To disable an existing rule, use `.add(schema, None)`.

### .set(options)

Override default options. Missed properties will not be changed.

## License

[MIT](https://github.com/tsutsu3/linkify-it-py/blob/master/LICENSE)
