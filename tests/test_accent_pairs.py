"""Pair rules for the whole font: accents, round dots and the named plain pairs, measured on every static.

An accent never brings a pair below what the same pair has with the unaccented base letters, up to 30 units, less 2
(`ACCENT_SLACK`). The checks run over every encoded letter, digit, punctuation mark and symbol on both sides of every accented
letter (and the typed `ị` and `ɨ` with a top mark, which shape as one glyph), at all 18 statics, with no feature, with the square
dots (`ss03`) and with the single-storey `a` (`cv04`).
"""
import unicodedata
from functools import lru_cache

import numpy as np
import pytest

from accent_lists import FEATURE_SETS, FLOOR, diaeresis_pair
from accents import accent_violation, base_of, cmap_characters, encoded_texts, is_accented
from conftest import ALL_FONTS, ALL_IDS, static_path, shaper
from typeface_production.checks.pairs import PairTable



@lru_cache(maxsize=3)
def whole_table(weight, italic, features_name):
    """The pair table of every encoded text at one static: (table, kerning matrix, gap matrix)."""
    table = PairTable(static_path(weight, italic), FEATURE_SETS[features_name], encoded_texts(weight, italic))
    everything = np.arange(len(table.texts))
    kern = table.kerning(everything, everything)
    return table, kern, table.gaps(everything, everything, kern)


@pytest.mark.parametrize("features_name", list(FEATURE_SETS))
@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_an_accent_never_closes_a_pair_below_the_unaccented_pair(weight, italic, features_name):
    """Every pair with an accented letter, on either side, keeps at least the smaller of the gap of the same pair with the
    unaccented base letters and 30 units, less 2. The diaeresis pairs held to 8 are left out."""
    table, kern, gap = whole_table(weight, italic, features_name)
    texts = table.texts
    accented = np.array([is_accented(t) for t in texts])
    reference = np.array([table.index.get(base_of(t), -1) if a else i for i, (t, a) in enumerate(zip(texts, accented))])
    xs, ys = np.nonzero((accented[:, None] | accented[None, :]) & ~np.isnan(kern))
    tight = []
    for x, y in zip(xs, ys):
        ref = np.inf
        if reference[x] >= 0 and reference[y] >= 0 and not np.isnan(gap[reference[x], reference[y]]):
            ref = gap[reference[x], reference[y]]
        found = accent_violation(texts[x], texts[y], accented[x], accented[y], gap[x, y], ref, weight, italic)
        if found:
            tight.append(found)
    assert tight == []


ROUND_DOT_SLACK = 2


@lru_cache(maxsize=1)
def round_dot_tables(weight, italic):
    """Every encoded character (no marks, no spaces), shaped with and without `ss03`, and the ones `ss03` swaps."""
    path = static_path(weight, italic)
    chars = [chr(c) for c in cmap_characters(weight, italic) if c > 32 and chr(c).isprintable() and not unicodedata.category(chr(c)).startswith("M")]
    plain, rounded = PairTable(path, {}, chars), PairTable(path, {"ss03": True}, chars)
    everything = np.arange(len(chars))
    k1, k2 = plain.kerning(everything, everything), rounded.kerning(everything, everything)
    dotted = np.array([plain.gids[i] != rounded.gids[i] for i in range(len(chars))])
    return chars, dotted, plain.gaps(everything, everything, k1), rounded.gaps(everything, everything, k2)


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_round_dot_pairs_keep_the_gap_of_the_default_pairs(weight, italic):
    """Every pair of encoded characters with a round-dot form on either side keeps at least the smaller of the default
    pair's gap and 30 units, less 2: `ss03` shares the default glyph's groups but not its glyph-to-glyph exceptions, so each
    exception needs a copy for the `.ss03` sibling."""
    chars, dotted, plain, rounded = round_dot_tables(weight, italic)
    xs, ys = np.nonzero((dotted[:, None] | dotted[None, :]) & ~np.isnan(plain) & ~np.isnan(rounded))
    tight = []
    for x, y in zip(xs, ys):
        a, b = chars[x], chars[y]
        if any(c in a + b for c in "\u2044") or diaeresis_pair(a, b, weight, italic):
            continue
        if np.isinf(plain[x, y]) or np.isinf(rounded[x, y]):
            continue
        if rounded[x, y] < min(plain[x, y], FLOOR) - ROUND_DOT_SLACK:
            tight.append((a + b, round(float(plain[x, y])), round(float(rounded[x, y]))))
    assert tight == []


# Plain pairs that closed in a weight of Public Sans: the bracket before the dotless and the hooked j, the brace before the euro
# sign, and the closing brackets after f.
PLAIN_PAIRS = ["[j", "{j", "[ȷ", "{ȷ", "}€", "f)", "f]", "f}"]


@pytest.mark.parametrize("weight,italic", ALL_FONTS, ids=ALL_IDS)
def test_named_plain_pairs_keep_30_units(weight, italic):
    s = shaper(weight, italic)
    tight = [(text, round(s.gap(text))) for text in PLAIN_PAIRS if s.gap(text) is not None and s.gap(text) < 30]
    assert tight == []
