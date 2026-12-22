"""This font's side of the nearest-ink floor (`floor.py`): feature sets, cases, variable weights and typed forms."""
from accent_lists import TOP_MARKS
from mark_lists import ATTACHING, STACKED


# The feature sets of the K20 tests below.
FEATURE_SETS = {
    "default": {},
    "alternates": {"ss01": True, "ss02": True, "ss03": True, "cv04": True},
    "letters": {"cv01": True, "cv03": True, "cv05": True},
    "figures": {"cv06": True, "zero": True},
}
SMALL_FIGURE_FEATURES = ("numr", "dnom", "subs", "sups")
FIGURE_VARIANTS = ("", "+cv06", "+zero", "+cv06+zero")
SMALL_SETS = tuple(tag + extra for tag in SMALL_FIGURE_FEATURES for extra in FIGURE_VARIANTS)
# A set is named by its features. Single features are here too: with several on together, a feature that another one swaps
# again never shows what it does alone.
PAIR_SETS = (
    "default", "ss01+ss02+ss03+cv04", "cv01+cv03+cv05", "cv06+zero",
    "ss01", "ss02", "ss03", "cv04", "cv01", "cv05", "case", "onum", "tnum", "tnum+onum", "ss02+cv05", "ss01+tnum",
    "ss03+case", "ss03+cv01+cv03+cv05", "ss03+tnum", "ss03+tnum+onum", "case+cv01+cv03+cv05", "case+ss01+ss02+ss03+cv04",
) + SMALL_SETS
FRACTION_SETS = tuple("frac" + extra for extra in FIGURE_VARIANTS)
FRACTION_SIGNS = "⁺⁻⁼⁽⁾₊₋₌₍₎+-−=()"
SIGN_SETS = ("default", "sups", "subs", "numr", "dnom", "frac")
CASES = [("pairs", s) for s in PAIR_SETS] + [("frac", s) for s in FRACTION_SETS] + [("signs", s) for s in SIGN_SETS]
# Variable fonts: the default pairs, `frac` and the signs, at the named instances and the midpoints between them.
VARIABLE_CASES = [c for c in CASES if c[0] != "pairs" or c[1] == "default"]
VARIABLE_WEIGHTS = tuple(range(100, 901, 50))
# Pairs left out, each with the measured reason. None yet.
EXEMPT = {}
TYPED_BASES = ("ị", "ɨ", "į", "ı", "i\u0307")  # the typed `i̇` (Lithuanian) is `i` + U+0307
DOUBLE_GRAVE = "\u030f"
# the capitals `Ị Į Ɨ İ` with a double grave, which no codepoint holds: one glyph each, kerned like `Ȉ`
TYPED_CAPITALS = tuple(c + DOUBLE_GRAVE for c in "\u1eca\u012e\u0197\u0130")
# `r` with a mark below and the double grave, typed: `ccmp` swaps in the narrow double grave
TYPED_R = tuple("r" + below + DOUBLE_GRAVE for below in "\u0323\u0331\u0327")


def typed_forms():
    """The typed `ị ɨ į ı i̇` with each top mark and the double grave."""
    return [base + mark for base in TYPED_BASES for mark in TOP_MARKS + DOUBLE_GRAVE]


def typed_rows():
    """The typed forms that shape to one glyph and are not one codepoint."""
    return typed_forms() + list(TYPED_CAPITALS)


def sequences():
    """The typed letters with marks that may shape to several glyphs."""
    return ATTACHING + STACKED + list(TYPED_R)


# Letters a feature changes only after another glyph: `sups` raises `h r s d t n` and the typed sequences on `d r s t` that
# `ccmp` makes one glyph (D42) after a superscript.
CHANGED_IN_CONTEXT = {"sups": (*"hrsdtn", "d\u0302", "t\u0300", "t\u0304", "t\u031b", "t\u0315", "r\u0325", "r\u0325\u0304",
                               "s\u0331", "s\u031b\u0304")}


def slash_left_out(name, first, second):
    """E3: a pair with the fraction slash counts only beside a typed form, or beside a figure in a small-figure set."""
    for slash, other in ((first, second), (second, first)):
        if slash == "\u2044":
            return not (other in typed_rows() or (name in SMALL_SETS and other in "0123456789"))
    return False
