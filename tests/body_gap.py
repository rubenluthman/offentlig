"""This font's values for the body gap (`checks.body_gap`), with the calls the tests make."""
import gzip
import json

from typeface_production.checks import body_gap as G
from typeface_production.checks.body_gap import Bodies, ink_distance

from conftest import ROOT, static_path
from open_pairs import PAIR_SETS, TYPED, _source_pairs, names
from accents import TYPED as ACCENT_TYPED
from saved import saved

TOLERANCE = 2.0  # 1 unit of the rule and 1 for the compiled rounding
WEIGHTS = ["Thin", "ExtraLight", "Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black"]
QUOTES = "‘“’”\"'‚„_"
QUOTE_GLYPHS = {"quoteleft", "quotedblleft", "quoteright", "quotedblright", "quotedbl", "quotesingle", "uni201A", "uni201E", "quotesinglbase", "quotedblbase", "underscore"}
LETTER_SETS = {name: features for name, features in PAIR_SETS.items() if name not in ("cv06", "zero", "onum", "numr", "dnom", "subs", "sups", "frac", "cv06+ss03", "zero+ss03", "onum+ss03", "onum+zero+cv06", "zero+tnum", "zero+tnum+onum")}


def marked_pair_data():
    """{(italic, first, second): body gaps before the fit at the nine weights} for the pairs the fit changed (`data/marked-letter-gaps.json.gz`)."""
    data = json.loads(gzip.open(ROOT / "tests" / "data" / "marked-letter-gaps.json.gz", "rt").read())
    return {(italic, first, second): gaps for italic in (False, True) for first, second, *gaps in data["italic" if italic else "upright"]}


def marked(weight, italic, sets=LETTER_SETS):
    """The `Marked` values of one static."""
    return G.Marked(tolerance=TOLERANCE, stem_tolerance=3, feature_sets=sets, typed=ACCENT_TYPED + TYPED, quotes=QUOTES,
                    quote_glyphs=frozenset(QUOTE_GLYPHS), joined_marks=frozenset({"horncomb"}), kerned=tuple(sorted(_source_pairs(italic))),
                    names=names(), before={(f, s): gaps[WEIGHTS.index(weight)] for (slant, f, s), gaps in marked_pair_data().items() if slant == italic})


class Body(G.Body):
    def __init__(self, path):
        italic = "Italic" in path.name
        weight = path.stem.split("-")[1].removesuffix("Italic") or "Regular"
        super().__init__(path, marked(weight, italic))


def _violations(path, values):
    found, measured = G.marked_violations(path, values)
    return found, len(measured)


def marked_violations(weight, italic, sets=LETTER_SETS):
    """The pairs of one static under the rule, and how many were measured."""
    return saved(_violations, static_path(weight, italic), marked(weight, italic, sets))
