"""The body gap of a pair: the nearest ink with every mark component (GDEF class 3) left out of both glyphs (K24).

A marked letter carries its mark above or below the body of the letter, so the mark says nothing about how near the next letter may come:
the gap between the bodies does. `base` gives the glyph without its marks, to compare a marked pair with the plain pair.
"""
import gzip
import json
import plistlib

import numpy as np
from fontTools.ttLib import TTFont

from conftest import ROOT
from test_ink_floor import Polyline, pair_distance


TOLERANCE = 2.0  # 1 unit of the rule and 1 for the compiled rounding
WEIGHTS = ["Thin", "ExtraLight", "Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black"]


def marked_pair_data():
    """{(italic, first, second): body gaps before the fit at the nine weights} for the pairs the fit changed (`data/marked-letter-gaps.json.gz`)."""
    data = json.loads(gzip.open(ROOT / "tests" / "data" / "marked-letter-gaps.json.gz", "rt").read())
    return {(italic, first, second): gaps for italic in (False, True) for first, second, *gaps in data["italic" if italic else "upright"]}


class Body:
    def __init__(self, path):
        self.tt = TTFont(path)
        self.order = {n: i for i, n in enumerate(self.tt.getGlyphOrder())}
        self.hm = self.tt["hmtx"].metrics
        self.glyf = self.tt["glyf"]
        self.cls = self.tt["GDEF"].table.GlyphClassDef.classDefs
        self.gs = self.tt.getGlyphSet()
        self.names = plistlib.loads((ROOT / "sources" / "OffentligSans-Regular.ufo" / "lib.plist").read_bytes())["public.postscriptNames"]
        self._contours = {}

    def by_name(self, name):
        """A glyph drawn without components whose name is a letter and its marks (`istroke_macroncomb`): the letter's glyph, keeping a suffix."""
        stem, dot, suffix = name.partition(".")
        if "_" not in stem or self.glyf[name].isComposite():
            return None
        first, *rest = stem.split("_")
        if not rest or not all(self.cls.get(self.names.get(r, r), 0) == 3 or r.endswith("comb") for r in rest):
            return None
        first = self.names.get(first, first)
        for candidate in (first + dot + suffix, first):
            if candidate in self.order:
                return candidate
        return None

    def marked(self, name):
        glyph = self.glyf[name]
        return (glyph.isComposite() and any(self.cls.get(c.glyphName, 0) == 3 for c in glyph.components)) or self.by_name(name) is not None

    def base(self, name):
        """The glyph without its marks: its first component that is not a mark (the glyph itself when it has none)."""
        if not self.marked(name):
            return name
        if self.by_name(name) is not None:
            return self.by_name(name)
        return next((c.glyphName for c in self.glyf[name].components if self.cls.get(c.glyphName, 0) != 3), None)

    def contours(self, name):
        if name not in self._contours:
            if self.by_name(name) is not None:
                self._contours[name] = self.contours(self.by_name(name))
            else:
                pen = Polyline(self.gs)
                glyph = self.glyf[name]
                if glyph.isComposite():
                    for component in glyph.components:
                        if self.cls.get(component.glyphName, 0) != 3:
                            glyph_name, transform = component.getComponentInfo()
                            pen.addComponent(glyph_name, transform)
                else:
                    self.gs[name].draw(pen)
                self._contours[name] = [np.array(c, dtype=float) for c in pen.contours if len(c) > 1]
        return self._contours[name]

    def gap(self, first, second, kern, cap=400.0):
        """Nearest ink between the bodies of two glyphs set side by side with this kerning."""
        return float(pair_distance({0: self.contours(first), 1: self.contours(second)}, 0, 1, self.hm[first][0] + kern, cap=cap))
