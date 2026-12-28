# Migrating from v2

`linkify-it-py` v3 is based on `linkify-it` v6.
For the v2 API, see the [v2 README](https://github.com/tsutsu3/linkify-it-py/blob/v2.2.3/README.md).

## markdown-it-py

Keep `linkify-it-py` v2 if you use linkify in markdown-it-py 4.4.0.
Its [`linkify` extra](https://github.com/executablebooks/markdown-it-py/blob/v4.4.0/pyproject.toml#L43) requires `linkify-it-py>=2.2.1,<3`.
Its linkify rule also calls `pretest()`, which v3 removed.

## Constructor

`LinkifyIt()` takes only the options.
Register schemas with `.add()`.
v3 reads the first argument as options. A schema dict there is ignored without an error.

```py
# v2
from linkify_it import LinkifyIt

linkify = LinkifyIt(None, {"fuzzy_email": False})
```

```py
# v3
from linkify_it import LinkifyIt

linkify = LinkifyIt({"fuzzy_email": False})
```

## Changed defaults

| Option | v2 | v3 |
| --- | --- | --- |
| `fuzzy_link` | `True` | `False` |
| `url_auth` | Not an option. Credentials are always recognized. | `False`. `http://user:pass@example.com` matches only `http://user`. |

Enable both options to recognize links without a prefix and URLs with credentials.

```py
# v3
from linkify_it import LinkifyIt

linkify = LinkifyIt({"fuzzy_link": True, "url_auth": True})
```

## Schema callbacks

Callbacks no longer get the `LinkifyIt` instance.
If a callback needs it, use the variable that holds it.

| v2 | v3 |
| --- | --- |
| `validate(self, text, pos)` | `validate(text, pos)` |
| `normalize(self, match)` | `normalize(match)` |

`linkify.re` is now a `REBuilder`, not a dict.
Use `linkify.re.src_ZPCc` in place of `self.re["src_ZPCc"]`.

A custom `validate` gets a window of the text.
The window has up to `max_length` characters on each side of the end of the prefix.
`pos` is the index right after the prefix in that window.

## Regex and alias rules

Pass a callable as `validate`.
v2 also took a regex or a string.
v2 searched the text after the prefix, so the regex needed `^`.
In v3, `match(text, pos)` starts at `pos`, so drop the `^`.
v2 also used `re.IGNORECASE` for a string regex. Add it to keep that behavior.

```py
# v2
import re

from linkify_it import LinkifyIt

linkify = LinkifyIt()
linkify.add("@", {"validate": re.compile(r"^\w{1,15}")})
```

```py
# v3
import re

from linkify_it import LinkifyIt

linkify = LinkifyIt()
mention = re.compile(r"\w{1,15}")


def validate_mention(text, pos):
    match = mention.match(text, pos)
    return len(match.group(0)) if match else 0


linkify.add("@", {"validate": validate_mention})
```

v3 has no alias rules.
To reuse the validator of another schema, call `test_schema_at()`.
If that schema has a custom `normalize`, pass it too.

```py
# v2
from linkify_it import LinkifyIt

linkify = LinkifyIt()
linkify.add("git:", "http:")
```

```py
# v3
from linkify_it import LinkifyIt

linkify = LinkifyIt()


def validate_git(text, pos):
    return linkify.test_schema_at(text, "http:", pos)


linkify.add("git:", {"validate": validate_git})
```

## Removed APIs

| v2 | v3 |
| --- | --- |
| `pretest(text)` | Use `test(text)`. It checks whether the text contains a link. `pretest()` could return `True` for text without one. |
| `SchemaError` | Removed. `add()` does not check the definition. |
| `linkify_it.ucre` | Use the `src_*` attributes of `REBuilder`. |
| `_on_compile()` | Override `REBuilder` methods in a subclass. Pass an instance as the `rebuilder` option. |
| `default_options`, `default_schemas` | Removed. |
| `tlds_2ch_src_re`, `tlds_default` | Removed. |

## Renamed keyword arguments

| v2 | v3 |
| --- | --- |
| `test_schema_at(text, name, position)` | `test_schema_at(text, schema, pos)` |

## New options

| Option | Use |
| --- | --- |
| `max_length` | Limit how far a link is checked after its prefix, and the number of elements in a URL path. Default `10000`. |
| `tlds` | Replace the TLD list for links without a prefix. Punycode TLDs (`xn--...`) still match. Emails do not use this list. |
| `rebuilder` | Use a custom `REBuilder`. See Examples 5 and 6 in the README. |

## Other matching changes

- IPv6 hosts are recognized in URLs, such as `http://[::1]:80/`, and in emails, such as `mailto:user@[IPv6:::1]`.
- The host of a link with a prefix has at most 11 labels, including the TLD.
  `http://a.b.c.d.e.f.g.h.i.j.k.l.com` is not linked.
- A link without a prefix cannot have a port.
  `example.com:8080/path` is not linked, even with `fuzzy_link` enabled.
- More of some URL paths are linked, such as nested brackets and Odysee links (`...:1`, `':0`).
- A `.` before `)` ends a link. `(See https://example.com/docs.)` links `https://example.com/docs`.
- An email without `mailto:` can match a TLD outside the `tlds` list, such as `user@example.invalid`.
