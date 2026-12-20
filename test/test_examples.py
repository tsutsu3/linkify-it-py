"""Port of linkify-it 6.1.2 examples/*.mjs.

examples/twitter.mjs is covered by test_api_twitter_rule in test_apis.py.
"""

import re

import pytest

from linkify_it import LinkifyIt, REBuilder


class CJKPairedBrackets(REBuilder):
    """examples/cjk-paired-brackets.mjs"""

    def get_path_extra(self):
        if not self.cache.get("src_path_extra"):
            self.cache["src_path_extra"] = re.compile(
                f"\\（(?:(?!{self.src_ZCc}|[）]).){{0,100}}\\）|"
                f"\\《(?:(?!{self.src_ZCc}|[》]).){{0,100}}\\》|"
            )

        return self.cache["src_path_extra"]


class DeeperScopes(REBuilder):
    """examples/nested-scopes-depth.mjs"""

    def nested_pair_re(self, open, close, depth=8):
        return super().nested_pair_re(open, close, depth)


CJK_SAMPLES = [
    "https://zh.wikipedia.org/wiki/（你让我）神魂颠倒",
    "https://zh.wikipedia.org/wiki/《BanG_Dream!》手游",
]

NESTED_SAMPLE = (
    "https://latex.codecogs.com/svg.latex?x=\\sqrt{\\sqrt{\\sqrt{\\sqrt{\\sqrt{x}}}}}"
)


@pytest.mark.parametrize("sample", CJK_SAMPLES)
def test_cjk_paired_brackets(sample):
    linkifyit = LinkifyIt({"rebuilder": CJKPairedBrackets()})

    assert linkifyit.match(sample)[0].text == sample


def test_nested_scopes_depth():
    linkifyit = LinkifyIt({"rebuilder": DeeperScopes()})

    assert linkifyit.match(NESTED_SAMPLE)[0].text == NESTED_SAMPLE


# =============================================================================
# Python-only: without the hooks the links stop early.
# =============================================================================
@pytest.mark.parametrize("sample", CJK_SAMPLES)
def test_cjk_paired_brackets_need_the_hook(sample):
    linkifyit = LinkifyIt()

    assert linkifyit.match(sample)[0].text == "https://zh.wikipedia.org/wiki/"


def test_nested_scopes_depth_needs_the_hook():
    linkifyit = LinkifyIt()

    assert (
        linkifyit.match(NESTED_SAMPLE)[0].text
        == "https://latex.codecogs.com/svg.latex?x=\\sqrt"
    )
