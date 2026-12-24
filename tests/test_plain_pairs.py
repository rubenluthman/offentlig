"""Every pair of plain characters keeps at least 30 units of ink gap, at all 18 statics.

"Plain" means every encoded letter, digit, punctuation mark and symbol that is not an accented letter (`test_accent_pairs.py` holds
those). Both orders of every pair are measured with no feature, with the square dots (`ss03`) and with the single-storey `a` (`cv04`).
Pair exceptions aim at 40 units and the floor is 30, as for the accent pairs.
"""
import pytest

import numpy as np

from conftest import shaper, static_path
from typeface_production.checks.pairs import PairTable
from accent_lists import FEATURE_SETS, FLOOR
from accents import cmap_characters, is_accented
from conftest import ALL_FONTS, ALL_IDS
from plain import plain_violation

import unicodedata



def plain_texts(weight, italic):
    chars = [chr(c) for c in cmap_characters(weight, italic) if c > 32 and unicodedata.category(chr(c))[0] in "LNPS"]
    return [c for c in chars if not is_accented(c)]


@pytest.mark.parametrize("features_name", list(FEATURE_SETS))
@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_plain_pairs_keep_30_units(weight, italic, features_name):
    table = PairTable(static_path(weight, italic), FEATURE_SETS[features_name], plain_texts(weight, italic), shaper=shaper(weight, italic))
    everything = np.arange(len(table.texts))
    kern = table.kerning(everything, everything)
    gap = table.gaps(everything, everything, kern)
    xs, ys = np.nonzero((gap < FLOOR) & ~np.isnan(kern))
    tight = [found for x, y in zip(xs, ys) if (found := plain_violation(table.texts[x], table.texts[y], gap[x, y]))]
    assert tight == []
