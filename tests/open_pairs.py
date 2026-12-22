"""This font's values for the word-space limit (`checks.open_pairs`), its source kerning and its pair lists (`checks.baselines`)."""
import plistlib
from functools import lru_cache

from typeface_production.checks import baselines as B
from typeface_production.checks import open_pairs as P
from typeface_production.checks import words as W
from typeface_production.checks.baselines import baseline_counts, dump_pairs as dump_baseline, file_counts, load_listed, load_pairs as load_baseline
from typeface_production.checks.open_pairs import base_name, has_no_ink_at_x_height, text_of
from typeface_production.checks.words import is_letter

from accent_lists import TOP_MARKS
from accents import TYPED as ACCENT_TYPED
from conftest import ROOT, static_path, ufo_path
from feature_pairs import ALTERNATE_SETS
from floor_lists import DOUBLE_GRAVE, FEATURE_SETS as FLOOR_SETS, TYPED_BASES, TYPED_CAPITALS
from typed_lists import CAPS, SCOPE

REAL_LIMIT, ART_LIMIT = 0.5, 0.8  # K24: the share of a word space a real-word and an artificial pair may open to
# Quote marks and the underscore have no ink at the x-height (the quotes sit above it, the underscore below), so they are measured only
# where the other glyph's ink faces most of their height (K24).
FACING = 0.8
SPACE_ROW = 250.0  # the height the white of `i i`, the word space, is measured at
WORDS = W.WordCounts(ordinary=3, capital=10)  # words with a letter pair that make it real: any pair, a lowercase letter before a capital

def is_real_pair(first, second):
    return W.is_real_pair(first, second, WORDS)


def shaper(weight, italic):
    return P.cached_shaper(static_path(weight, italic))


class Kerning:
    """The source kerning of one master, resolved the way the compiler does (glyph, glyph-to-group, group-to-glyph, group pair)."""

    def __init__(self, name):
        folder = ufo_path(name)
        self.kern = plistlib.loads((folder / "kerning.plist").read_bytes())
        self.groups = plistlib.loads((folder / "groups.plist").read_bytes())
        self.g1 = {x: n for n, ms in self.groups.items() if n.startswith("public.kern1.") for x in ms}
        self.g2 = {x: n for n, ms in self.groups.items() if n.startswith("public.kern2.") for x in ms}
        self.names = plistlib.loads((ufo_path("Regular") / "lib.plist").read_bytes())["public.postscriptNames"]
        self.source = {v: k for k, v in self.names.items()}

    def effective(self, a, b):
        for x, y in ((a, b), (a, self.g2.get(b)), (self.g1.get(a), b), (self.g1.get(a), self.g2.get(b))):
            if x is not None and y is not None and y in self.kern.get(x, {}):
                return self.kern[x][y]
        return 0

    def pairs_from(self, minimum):
        """Every (first, second) source glyph pair whose effective kerning is at least `minimum`."""
        seen = set()
        for a, d in self.kern.items():
            for b, v in d.items():
                if v < minimum:
                    continue
                for x in (self.groups[a] if a.startswith("public.kern1.") else [a]):
                    for y in (self.groups[b] if b.startswith("public.kern2.") else [b]):
                        if (x, y) not in seen and self.effective(x, y) == v:
                            seen.add((x, y))
                            yield x, y, v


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
        kerning = Kerning(master + style)
        found.update((kerning.names.get(x, x), kerning.names.get(y, y)) for x, y, _ in kerning.pairs_from(-10**6))
    return frozenset(found)


def source_pairs(italic, order):
    """The (first, second) built glyph names of every pair the three masters of a slant kern, by group or by exception, whose glyphs the
    font has. The pair texts do not shape all of them (a square dot on one letter of the pair only), so the measures add them by glyph."""
    return sorted((a, b) for a, b in _source_pairs(italic) if a in order and b in order)


def names():
    return plistlib.loads((ufo_path("Regular") / "lib.plist").read_bytes())["public.postscriptNames"]


def spacing(italic, sets=PAIR_SETS):
    """The `Spacing` of one slant."""
    return P.Spacing(real=REAL_LIMIT, artificial=ART_LIMIT, facing=FACING, space_row=SPACE_ROW, words=WORDS, feature_sets=sets,
                     typed=ACCENT_TYPED + TYPED, helper_texts=tuple(c + s for s in SCOPE for c in CAPS),
                     helper_sets=({}, {"cv04": True}, {"ss03": True}), kerned=tuple(sorted(_source_pairs(italic))), names=names())


def pair_texts(weight, italic):
    return P.pair_texts(static_path(weight, italic), spacing(italic))


def table_of(weight, italic, features, texts):
    return P.table_of(static_path(weight, italic), features, texts)


class Font(P.Font):
    def __init__(self, path, shaper=None):
        super().__init__(path, spacing(False), shaper)


class Measure(P.Measure):
    def __init__(self, weight, italic, sets=PAIR_SETS):
        super().__init__(static_path(weight, italic), spacing(italic, sets))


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


def write_counts(accepted, counts):
    B.write_counts(BASELINE_COUNTS, COUNTS_HEADER, accepted, counts)


def against_baseline(found, listed, worse):
    return B.against_baseline(found, listed, worse, LIST_RULES)


def baseline_failure(kind, found, listed, worse):
    return B.baseline_failure(found, listed, worse, B.ListRules(slack=LIST_RULES.slack, command=f"scripts/write_pair_baselines.py {kind}"))
