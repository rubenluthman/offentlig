"""How far kerning opens a pair, as a share of a word space (K24).

The white between two glyphs is measured at y = 250 (the x-height band) between the ink of the first and the ink of the second, with the
pair's kerning; where one glyph has no ink there (marks, superscripts, `⁄`), at the narrowest white over the heights both inks share.
A word space is the same white in `i i`. A pair of two letters that some language's alphabet holds side by side is a real-word pair
(limit 50 % of a word space); any other pair is artificial (limit 80 %). Language data: the exemplar characters of the Latin-script
languages in `gflanguages` (CLDR and Hyperglot). Lithuanian and Vietnamese spelling puts one stress or tone mark in a word or syllable, so
two marked letters are not a real pair there.
"""
import collections
import itertools
import plistlib
import unicodedata as ud
from functools import lru_cache

import numpy as np
from fontTools import agl
from fontTools.ttLib import TTFont

from conftest import ROOT
from ink import fast_distance  # noqa: F401  (imported for the callers' convenience)

REAL_LIMIT, ART_LIMIT = 0.5, 0.8
PLAIN = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
STRESS = {"́", "̀", "̃"}
ONE_MARK = {"lt_Latn": STRESS, "vi_Latn": STRESS | {"̉", "̣"}}
OPEN = set("([{“‘„‚«‹\"'¿¡-‐–—/*#@0123456789")
CLOSE = set(")]}”’»›\"'.,:;!?…-‐–—/*%0123456789")
SOURCES = ROOT / "sources"
# Quote marks and the underscore have no ink at the x-height (the quotes sit above it, the underscore below), so the white of a pair reads huge
# there (K24): they stay out of the limit.
NO_INK_AT_X_HEIGHT = {"quoteleft", "quotedblleft", "quoteright", "quotedblright", "quotesingle", "quotedbl", "underscore"}


def has_no_ink_at_x_height(name):
    """True for a quote mark above the x-height or the underscore, with any `.ss03` or `.case` suffix."""
    return name.split(".")[0] in NO_INK_AT_X_HEIGHT


@lru_cache(maxsize=None)
def language_data():
    from gflanguages import LoadLanguages
    who = collections.defaultdict(set)
    for lid, lang in LoadLanguages().items():
        if not lang.id.endswith("_Latn"):
            continue
        for field in ("base", "auxiliary"):
            for token in getattr(lang.exemplar_chars, field).split():
                token = ud.normalize("NFC", token.strip("{}"))
                if token and ud.category(token[0])[0] == "L":
                    who[token].add(lid)
    marked = {lang: {g for g in who if lang in who[g] and marks & set(ud.normalize("NFD", g))} for lang, marks in ONE_MARK.items()}
    return who, marked


def languages_of(text):
    who, _ = language_data()
    if text in who:
        return who[text]
    return who.get(text.lower(), set()) | who.get(text.upper(), set())


def is_letter(text):
    return bool(text) and ud.category(text[0])[0] == "L" and ud.category(text[0]) != "Lm"


def is_real_pair(first, second):
    """True when one language's spelling puts the two characters side by side (a letter beside punctuation counts when the mark touches words on that side)."""
    _, marked = language_data()
    if is_letter(first) and is_letter(second):
        if first == first.lower() != first.upper() and second == second.upper() != second.lower():
            return False
        common = languages_of(first) & languages_of(second)
        for lang, letters in marked.items():
            if lang in common and first.lower() in letters and second.lower() in letters:
                common = common - {lang}
        return bool(common)
    if is_letter(first) or is_letter(second):
        letter, other, side = (first, second, CLOSE) if is_letter(first) else (second, first, OPEN)
        return bool(languages_of(letter)) and bool(other) and all(ch in side for ch in other)
    return True


def xs_at(contours, y):
    out = []
    for c in contours:
        pts = np.vstack([c, c[:1]])
        y1, y2 = pts[:-1, 1], pts[1:, 1]
        m = (y1 - y) * (y2 - y) < 0
        x1, x2 = pts[:-1, 0][m], pts[1:, 0][m]
        out.extend(x1 + (y - y1[m]) * (x2 - x1) / (y2[m] - y1[m]))
    return out


class Font:
    """One built static: the white of a pair and the word space."""

    def __init__(self, path):
        from test_ink_floor import glyph_contours
        self.tt = TTFont(path)
        self.order = {n: k for k, n in enumerate(self.tt.getGlyphOrder())}
        self.hm = self.tt["hmtx"].metrics
        self.cmap = self.tt.getBestCmap()
        self.rev = {n: chr(c) for c, n in self.cmap.items()}
        self.contours, self.bounds = glyph_contours(path)
        i, space = self.cmap[ord("i")], self.cmap[ord(" ")]
        self.word = self.white(i, i, self.hm[i][0] + self.hm[space][0], True)[0]

    def white(self, a, b, offset, letters):
        ca, cb = self.contours[self.order[a]], self.contours[self.order[b]]
        xa, xb = xs_at(ca, 250.0), xs_at(cb, 250.0)
        if xa and xb and letters:
            return min(xb) + offset - max(xa), True
        ba, bb = self.bounds[self.order[a]], self.bounds[self.order[b]]
        lo, hi = max(ba[1], bb[1]), min(ba[3], bb[3])
        if not hi > lo:
            return None, False
        best = None
        for y in np.linspace(lo + 1, hi - 1, 40):
            xa, xb = xs_at(ca, y), xs_at(cb, y)
            if xa and xb:
                g = min(xb) + offset - max(xa)
                best = g if best is None else min(best, g)
        return best, False


class Kerning:
    """The source kerning of one master, resolved the way the compiler does (glyph, glyph-to-group, group-to-glyph, group pair)."""

    def __init__(self, name):
        folder = SOURCES / f"OffentligSans-{name}.ufo"
        self.kern = plistlib.loads((folder / "kerning.plist").read_bytes())
        self.groups = plistlib.loads((folder / "groups.plist").read_bytes())
        self.g1 = {x: n for n, ms in self.groups.items() if n.startswith("public.kern1.") for x in ms}
        self.g2 = {x: n for n, ms in self.groups.items() if n.startswith("public.kern2.") for x in ms}
        self.names = plistlib.loads((SOURCES / "OffentligSans-Regular.ufo" / "lib.plist").read_bytes())["public.postscriptNames"]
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


def text_of(name, rev, names):
    base = name.split(".")[0]
    if base == "idotaccent":
        return "i"
    built = names.get(base, base)
    if built in rev:
        return rev[built]
    if base in rev:
        return rev[base]
    if "_" in base:
        parts = [text_of(x, rev, names) for x in base.split("_")]
        return ud.normalize("NFC", "".join(parts)) if all(parts) else None
    text = agl.toUnicode(built)
    return ud.normalize("NFC", text) if text else None


def base_name(font, name, text):
    """The glyph of the same letter without accents, keeping the alternates the plain letter has (`I.cv05`)."""
    if not is_letter(text):
        return name
    base = ud.normalize("NFD", text)[0]
    base = {"ı": "i", "ȷ": "j"}.get(base, base)
    plain = font.cmap.get(ord(base))
    if plain is None:
        return None
    parts = name.split(".")[1:]
    for k in range(len(parts), 0, -1):
        for combo in itertools.combinations(parts, k):
            candidate = plain + "." + ".".join(combo)
            if candidate in font.order:
                return candidate
    return plain
