"""A composite letter takes the room of the letter it is built on: same advance, base component not shifted.
A precomposed letter takes the room of its base letter, however it is drawn. Only the upright styles are held to this: the italic
accented letters get their plain letter's width with the italic kerning refit (ROADMAP.md).

`KEEP` lists the glyphs that are wider on purpose, one reason each. Widths are units of 2000 per em.
"""
import unicodedata

import pytest

from conftest import STATIC_IDS, STATICS, static_path
from fontTools.ttLib import TTFont

UPRIGHTS = [weight for weight, italic in STATICS if not italic]
UPRIGHT_IDS = [name for (_, italic), name in zip(STATICS, STATIC_IDS) if not italic]

TWO_LETTERS = "two letters in one glyph"
CARON = "the apostrophe caron stands beside the stem (D22)"
DOT = "the middle dot stands beside the stem"
CARON_SS02 = "the apostrophe caron beside an `l.ss02`, which keeps its own width (E12)"
DOT_SS02 = "the middle dot beside an `l.ss02`, which keeps its own width (E12, K16)"
WIDE_MARK = "the mark is wider than the dotless i, and the upright advance holds it"
PRIMES = "two or three primes in one glyph"

KEEP = {
    **dict.fromkeys(["uni0132", "uni0132.cv01", "uni0132.cv05", "uni0132.cv01.cv05", "uni0133", "ij.ss03",
                     "fi", "fi.ss03", "fl", "fl.ss02"], TWO_LETTERS),
    **dict.fromkeys(["dcaron", "lcaron", "tcaron"], CARON),
    "lcaron.ss02": CARON_SS02,
    **dict.fromkeys(["Ldot", "Ldot.ss03", "ldot", "ldot.ss03"], DOT),
    **dict.fromkeys(["ldot.ss02", "ldot.ss02.ss03"], DOT_SS02),
    **dict.fromkeys(["idieresis", "idieresis.ss03", "imacron", "itilde", "uni020B", "imacron_acutecomb",
                     "idotbelow_macroncomb", "idotbelow_macroncomb.ss03", "idotbelow_tildecomb",
                     "idotbelow_tildecomb.ss03", "idotbelow_dieresiscomb", "idotbelow_dieresiscomb.ss03",
                     "iogonek_macroncomb", "iogonek_tildecomb", "iogonek_dieresiscomb",
                     "iogonek_dieresiscomb.ss03"], WIDE_MARK),
    "second": PRIMES,
    "uni2034": PRIMES,
    "florin.tf": "tabular figure width",
    "uni2116": "an N followed by a raised o",
}
ROUNDING = "the upright sources hold this advance to three decimals, one unit short of `a.cv04`'s at Light"
KEEP.update(dict.fromkeys(["acaron.cv04", "adieresismacron.cv04", "adieresismacron.cv04.ss03", "adotaccent.cv04",
                     "adotaccent.cv04.ss03"], ROUNDING))


def uneven(tt):
    """Names of the composite letters whose advance or base offset differs from the base letter's."""
    glyf, hmtx = tt["glyf"], tt["hmtx"]
    char = {}
    for code, name in tt.getBestCmap().items():
        char.setdefault(name, chr(code))
    checked, wrong = 0, set()
    for name in tt.getGlyphOrder():
        if not glyf[name].isComposite():
            continue
        base = glyf[name].components[0]
        letter = char.get(base.glyphName, char.get(base.glyphName.split(".")[0]))
        if letter is None or not unicodedata.category(letter).startswith("L"):
            continue
        checked += 1
        if hmtx[name][0] != hmtx[base.glyphName][0] or base.x:
            wrong.add(name)
    assert checked > 500, checked
    return wrong


@pytest.mark.parametrize("weight", UPRIGHTS, ids=UPRIGHT_IDS)
def test_composite_letters_keep_the_base_width(weight):
    assert sorted(uneven(TTFont(static_path(weight, False))) - set(KEEP)) == []


def test_every_width_exemption_is_still_needed():
    seen = set()
    for weight in UPRIGHTS:
        seen |= uneven(TTFont(static_path(weight, False)))
    assert sorted(set(KEEP) - seen) == []


def direct_base(letter):
    """The letter a precomposed letter adds its marks to (ứ: ư), or None if it has no marks."""
    parts = unicodedata.normalize("NFD", letter)
    if len(parts) < 2 or not unicodedata.combining(parts[1]):
        return None
    horn = "\u031b"
    base = unicodedata.normalize("NFC", parts[0] + horn) if horn in parts else parts[0]
    if base == letter:
        return None
    # A mark above `i` or `j` takes the place of the dot, so such a letter is built on the dotless one.
    if base in "ij" and any(unicodedata.combining(mark) == 230 for mark in parts[1:]):
        base = {"i": "\u0131", "j": "\u0237"}[base]
    return base


@pytest.mark.parametrize("weight", UPRIGHTS, ids=UPRIGHT_IDS)
def test_precomposed_letters_keep_the_base_width(weight):
    tt = TTFont(static_path(weight, False))
    hmtx, cmap = tt["hmtx"], tt.getBestCmap()
    checked, wrong = 0, []
    for code, name in cmap.items():
        letter = chr(code)
        if not unicodedata.category(letter).startswith("L"):
            continue
        base = direct_base(letter)
        if base is None or ord(base) not in cmap or name in KEEP:
            continue
        checked += 1
        if hmtx[name][0] != hmtx[cmap[ord(base)]][0]:
            wrong.append(f"{letter} {name} {hmtx[name][0] - hmtx[cmap[ord(base)]][0]:+}")
    assert checked > 400, checked
    assert wrong == []
