"""This font's values for the word-space limit (`checks.open_pairs`), its source kerning and its pair lists (`checks.baselines`)."""
import plistlib
from functools import lru_cache

from typeface_production.checks import baselines as B
from typeface_production.checks import open_pairs as P
from typeface_production.checks import words as W
from typeface_production.checks.baselines import file_counts, load_listed
from typeface_production.checks.open_pairs import base_name
from typeface_production.checks.pairs import text_of
from typeface_production.kerning.sources import Kerning

from accent_lists import TOP_MARKS
from accents import TYPED as ACCENT_TYPED
from conftest import ROOT, static_path, ufo_path
from feature_pairs import ALTERNATE_SETS
from floor_lists import DOUBLE_GRAVE, FEATURE_SETS as FLOOR_SETS, TYPED_BASES, TYPED_CAPITALS
from saved import saved
from typed_lists import CAPS, SCOPE

REAL_LIMIT, ART_LIMIT = 0.5, 0.8  # K24: the share of a word space a real-word and an artificial pair may open to
# Quote marks and the underscore have no ink at the x-height (the quotes sit above it, the underscore below), so they are measured only
# where the other glyph's ink faces most of their height (K24).
FACING = 0.8
SPACE_ROW = 250.0  # the height the white of `i i`, the word space, is measured at
WORDS = W.WordCounts(ordinary=3, capital=10)  # words with a letter pair that make it real: any pair, a lowercase letter before a capital

def is_real_pair(first, second):
    return W.is_real_pair(first, second, WORDS)


# The feature sets the pair measures run over: each alternate and the combinations of `feature_pairs.py`, the square dots, and the
# small figures. A pair of glyphs is measured once, the first time a set shapes it.
PAIR_SETS = {"default": {}, "ss03": {"ss03": True}, **ALTERNATE_SETS, "alternates": FLOOR_SETS["alternates"], "letters": FLOOR_SETS["letters"],
             **{f: {f: True} for f in ("numr", "dnom", "subs", "sups", "frac")},
             # `case` swaps the backslash, so the slashed tabular zeros meet the plain backslash only without it
             "zero+tnum": {"zero": True, "tnum": True}, "zero+tnum+onum": {"zero": True, "tnum": True, "onum": True},
             # the combinations of every alternate hold `tnum`, which hides the proportional figures that meet the other alternates there
             **{f"{name}, proportional": {f: v for f, v in ALTERNATE_SETS[name].items() if f != "tnum"} for name in ("all", "all, lining figures")}}


TYPED = tuple(["i\u0307" + m for m in TOP_MARKS + DOUBLE_GRAVE] + [b + DOUBLE_GRAVE for b in TYPED_BASES] + list(TYPED_CAPITALS))


@lru_cache(maxsize=None)
def _source_pairs(italic):
    style = "Italic" if italic else ""
    found = set()
    for master in ("Thin", "Regular", "Black"):
        kerning = Kerning(ufo_path(master + style), names())
        found.update((kerning.names.get(x, x), kerning.names.get(y, y)) for x, y, _ in kerning.pairs_from(-10**6))
    return frozenset(found)


def names():
    return plistlib.loads((ufo_path("Regular") / "lib.plist").read_bytes())["public.postscriptNames"]


def spacing(italic, sets=PAIR_SETS):
    """The `Spacing` of one slant."""
    return P.Spacing(real=REAL_LIMIT, artificial=ART_LIMIT, facing=FACING, space_row=SPACE_ROW, words=WORDS, feature_sets=sets,
                     typed=ACCENT_TYPED + TYPED, helper_texts=tuple(c + s for s in SCOPE for c in CAPS),
                     helper_sets=({}, {"cv04": True}, {"ss03": True}), kerned=tuple(sorted(_source_pairs(italic))), names=names())


class Font(P.Font):
    def __init__(self, path, shaper=None):
        super().__init__(path, spacing(False), shaper)


def _over_limit(path, values):
    measure = P.Measure(path, values)
    return measure.over, int(measure.measured.sum())


def over_limit(weight, italic, sets=PAIR_SETS):
    """The pairs of one static over their word-space limit, and how many were measured."""
    return saved(_over_limit, static_path(weight, italic), spacing(italic, sets))


DATA = ROOT / "tests" / "data"
LIMIT_BASELINE = DATA / "limit-baseline.tsv.xz"
MARKED_BASELINE = DATA / "marked-letter-baseline.tsv.xz"
OVERKERNED_BASELINE = DATA / "overkerned-baseline.tsv.xz"
BASELINE_COUNTS = DATA / "pair-baseline-counts.tsv"
COUNTS_HEADER = ("# Pairs listed in limit-baseline.tsv.xz and marked-letter-baseline.tsv.xz: list, static, pairs. Written by scripts/write_pair_baselines.py.\n"
                 "# An `accepted` line records a run that added pairs or made listed ones worse.\n")
LIST_RULES = B.ListRules(slack=1.0)


def read_counts():
    return B.read_counts(BASELINE_COUNTS)


def baseline_failure(kind, found, listed, worse):
    return B.baseline_failure(found, listed, worse, B.ListRules(slack=LIST_RULES.slack, command=f"scripts/write_pair_baselines.py {kind}"))
