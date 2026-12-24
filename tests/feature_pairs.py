"""This font's alternate sets for `checks.pair_rules.FeaturePairs`."""
from functools import lru_cache

import numpy as np
from typeface_production.checks import pair_rules as R

from accent_lists import DIAERESIS_MIN, FLOOR, diaeresis_pair
from accents import rules
from conftest import static_path
from saved import saved

ALL_FEATURES = ["ss01", "ss02", "ss03", "cv01", "cv03", "cv04", "cv05", "cv06", "zero", "onum", "tnum", "case"]
# Each alternate on its own, then the combinations where two alternates meet in one pair.
ALTERNATE_SETS = {
    **{name: {name: True} for name in ("ss01", "ss02", "cv01", "cv03", "cv04", "cv05", "cv06", "zero", "onum", "tnum", "case")},
    "cv04+ss03": {"cv04": True, "ss03": True},
    "salt+ss03": {"salt": True, "ss03": True},
    "onum+zero+cv06": {"onum": True, "zero": True, "cv06": True},
    "tnum+onum": {"tnum": True, "onum": True},
    **{f"{name}+ss03": {name: True, "ss03": True} for name in ("ss01", "ss02", "cv01", "cv03", "cv05", "cv06", "zero", "onum", "tnum", "case")},
    "all": {name: True for name in ALL_FEATURES},
    "all, lining figures": {name: True for name in ALL_FEATURES if name != "onum"},
}


class FeaturePairs(R.FeaturePairs):
    def __init__(self, weight, italic, features, texts=None):
        self.weight, self.italic = weight, italic
        super().__init__(static_path(weight, italic), features, rules(weight, italic), texts)

    def pair_chunks(self, focus=(), size=20000):
        """The pairs of the package's `pair_chunks` that are closer than the highest floor, as lists of at most `size`. No rule can fail
        on another pair, and measuring whole blocks of pairs to find these takes a tenth of the time of measuring each pair."""
        table, limit = self.table, max(FLOOR, DIAERESIS_MIN)
        everything = np.arange(len(table.texts))
        if focus == "meeting":
            changed = np.nonzero(self.changed)[0]
            blocks = [(changed, changed)]
        else:
            held = np.ones(len(everything), dtype=bool) if focus == "all" else self.changed | np.isin(table.texts, list(focus))
            blocks = [(np.nonzero(held)[0], everything), (np.nonzero(~held)[0], np.nonzero(held)[0])]
        close = []
        for left, right in blocks:
            if len(left) and len(right):
                gap = table.gaps(left, right, table.kerning(left, right))
                close += [(int(left[a]), int(right[b])) for a, b in zip(*np.nonzero(gap < limit))]
        close.sort()
        for start in range(0, len(close), size):
            yield close[start : start + size]


def combination_texts(weight, italic, features):
    return R.combination_texts(static_path(weight, italic), features, rules(weight, italic))


@lru_cache(maxsize=1)
def every_default_pair(weight, italic):
    """The pairs of every encoded text with no feature. One font's sets run after each other."""
    return FeaturePairs(weight, italic, {})


def alternate_pairs(path, weight, italic, features):
    """The pairs with an alternate that break the plain or accent rule, and those closer than the default pair of the same characters
    (see the test below), as (pair, gap, default gap). `path`, the font of `weight` and `italic`, names the saved measure."""
    on = FeaturePairs(weight, italic, features)
    return on.violations(), tight_against_default(on, every_default_pair(weight, italic))


def alternate_result(weight, italic, features_name):
    """`alternate_pairs`, worked out once for the two tests that read it."""
    return saved(alternate_pairs, static_path(weight, italic), weight, italic, ALTERNATE_SETS[features_name])


def tight_against_default(on, off, focus=()):
    """The pairs of `on` (a `FeaturePairs` with features) closer than the same characters in `off` (the same texts, no feature), as
    (pair, gap, default gap)."""
    texts = on.table.texts
    tight = []
    for todo in on.pair_chunks(focus):
        todo = [(a, b) for a, b in todo if texts[a] in off.table.index and texts[b] in off.table.index]
        gap_on = on.table.gaps_pairs(todo, on.table.kerning_pairs(todo))
        pairs_off = [(off.table.index[texts[a]], off.table.index[texts[b]]) for a, b in todo]
        gap_off = off.table.gaps_pairs(pairs_off, off.table.kerning_pairs(pairs_off))
        for (a, b), x, y in zip(todo, gap_on, gap_off):
            if np.isnan(x) or np.isnan(y) or np.isinf(y):
                continue
            if any(c in texts[a] + texts[b] for c in "⁄") or diaeresis_pair(texts[a], texts[b], on.weight, on.italic):
                continue  # the fraction slash overlaps figures (`frac` builds fractions); the diaeresis pairs keep 8 (above)
            if x < min(y, FLOOR) - 2 and on.ruled(a, b):
                tight.append((texts[a] + texts[b], round(float(x)), round(float(y))))
    return tight
