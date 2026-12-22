"""This font's values for the plain and accent rules (`checks.pair_rules`), with the calls the tests make."""
from functools import lru_cache

from fontTools.ttLib import TTFont
from typeface_production.checks import pair_rules as R
from typeface_production.checks.pair_rules import is_accented

from accent_lists import ACCENT_SLACK, CLOSING_PUNCTUATION, DIAERESIS_MIN, FLOOR, OPENING_PUNCTUATION, TOP_MARKS, diaeresis_pair
from conftest import static_path
from plain_lists import LEFT_OUT

TYPED = tuple(base + mark for base in "ịɨįı" for mark in TOP_MARKS)
TYPED_BASE_OF = {"ị": "i", "ı": "i", "į": "į", "ɨ": "ɨ"}


@lru_cache(maxsize=None)
def rules(weight="", italic=False):
    """The `PairRules` of one static."""
    return R.PairRules(floor=FLOOR, accent_slack=ACCENT_SLACK, opening=OPENING_PUNCTUATION, closing=CLOSING_PUNCTUATION, typed=TYPED,
                       typed_bases=TYPED_BASE_OF, own_floor=lambda a, b: DIAERESIS_MIN if diaeresis_pair(a, b, weight, italic) else None,
                       left_out=LEFT_OUT)


@lru_cache(maxsize=None)
def cmap_characters(weight, italic):
    return sorted(TTFont(static_path(weight, italic)).getBestCmap())


def encoded_texts(weight, italic):
    return R.encoded_texts(static_path(weight, italic), rules(weight, italic))


def base_of(text):
    return R.base_of(text, rules())


def accent_violation(a, b, accented_a, accented_b, gap, ref, weight="", italic=False):
    return R.accent_violation(a, b, accented_a, accented_b, gap, ref, rules(weight, italic))
