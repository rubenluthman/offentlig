"""Which texts are accented, what their base letters are, and the gap an accented pair has to keep."""
import unicodedata
from functools import lru_cache

import numpy as np
from fontTools.ttLib import TTFont

from accent_lists import ACCENT_SLACK, CLOSING_PUNCTUATION, DIAERESIS_MIN, FLOOR, OPENING_PUNCTUATION, TOP_MARKS, diaeresis_pair
from conftest import static_path


@lru_cache(maxsize=None)
def cmap_characters(weight, italic):
    return sorted(TTFont(static_path(weight, italic)).getBestCmap())


def encoded_texts(weight, italic):
    """Every encoded letter, digit, punctuation mark and symbol, then the typed `ị` and `ɨ` with a top mark."""
    chars = [chr(c) for c in cmap_characters(weight, italic) if c > 32 and unicodedata.category(chr(c))[0] in "LNPS"]
    return chars + [base + mark for base in "ịɨįı" for mark in TOP_MARKS]


def is_accented(text):
    if len(text) == 2:
        return True
    return unicodedata.category(text) in ("Lu", "Ll") and len(unicodedata.normalize("NFD", text)) > 1


def base_of(text):
    if len(text) == 2:
        return "i" if text[0] in "ịı" else ("į" if text[0] == "į" else "ɨ")
    return unicodedata.normalize("NFD", text)[0]


def accent_violation(a, b, accented_a, accented_b, gap, ref, weight="", italic=False):
    """None, or (pair, gap, reference gap) when a pair with an accented letter breaks the rule above: `ref` is the gap of the
    same pair with the unaccented base letters (inf when there is none). The diaeresis pairs held to 8 in ExtraBold/Black Italic fail below 8 units."""
    if (len(b) == 1 and b in CLOSING_PUNCTUATION and accented_a) or (len(a) == 1 and a in OPENING_PUNCTUATION and accented_b):
        # brackets and quotes keep the 30 units of test_accented_letters_clear_the_punctuation_next_to_them, with no slack
        return (a + b, round(float(gap)), None) if gap < FLOOR else None
    if diaeresis_pair(a, b, weight, italic):
        return (a + b, round(float(gap)), None) if gap < DIAERESIS_MIN else None
    if gap < min(ref, FLOOR) - ACCENT_SLACK:
        return (a + b, round(float(gap)), round(float(ref)) if ref != np.inf else None)
    return None
