"""The body gap of a pair: the nearest ink with every mark component (GDEF class 3) left out of both glyphs (K24).

A marked letter carries its mark above or below the body of the letter, so the mark says nothing about how near the next letter may come:
the gap between the bodies does. `base` gives the glyph without its marks, to compare a marked pair with the plain pair.
"""
import gzip
import json
import plistlib

import numpy as np
from fontTools.ttLib import TTFont

from conftest import ROOT, static_path, ufo_path
from floor import pair_distance
from typeface_production.checks.ink import Polyline, fast_distance
from typeface_production.checks.pairs import glyph_codepoints
from open_pairs import PAIR_SETS, GlyphKerning, is_letter, pair_texts, shaper, source_pairs, table_of, text_of


TOLERANCE = 2.0  # 1 unit of the rule and 1 for the compiled rounding
WEIGHTS = ["Thin", "ExtraLight", "Light", "Regular", "Medium", "SemiBold", "Bold", "ExtraBold", "Black"]


def marked_pair_data():
    """{(italic, first, second): body gaps before the fit at the nine weights} for the pairs the fit changed (`data/marked-letter-gaps.json.gz`)."""
    data = json.loads(gzip.open(ROOT / "tests" / "data" / "marked-letter-gaps.json.gz", "rt").read())
    return {(italic, first, second): gaps for italic in (False, True) for first, second, *gaps in data["italic" if italic else "upright"]}


def ink_distance(point, contours):
    """0 where `point` lies inside the ink of `contours` (even-odd), else its distance to the nearest edge."""
    x, y = point
    inside, best = False, 1e9
    for c in contours:
        a, b = c, np.roll(c, -1, axis=0)
        crosses = (a[:, 1] > y) != (b[:, 1] > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            at = a[:, 0] + (y - a[:, 1]) * (b[:, 0] - a[:, 0]) / (b[:, 1] - a[:, 1])
        inside ^= bool(np.count_nonzero(crosses & (at > x)) % 2)
        d = b - a
        length = (d ** 2).sum(axis=1)
        t = np.clip(((x - a[:, 0]) * d[:, 0] + (y - a[:, 1]) * d[:, 1]) / np.where(length == 0, 1, length), 0, 1)
        best = min(best, float(np.hypot(a[:, 0] + t * d[:, 0] - x, a[:, 1] + t * d[:, 1] - y).min()))
    return 0.0 if inside else best


class Body:
    def __init__(self, path):
        self.tt = TTFont(path)
        self.order = {n: i for i, n in enumerate(self.tt.getGlyphOrder())}
        self.hm = self.tt["hmtx"].metrics
        self.glyf = self.tt["glyf"]
        self.cls = self.tt["GDEF"].table.GlyphClassDef.classDefs
        self.gs = self.tt.getGlyphSet()
        self.names = plistlib.loads((ufo_path("Regular") / "lib.plist").read_bytes())["public.postscriptNames"]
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
            if self.by_name(name) is not None and "horncomb" in name.partition(".")[0].split("_"):
                self._contours[name] = self._body_of_horned(name)
            elif self.by_name(name) is not None:
                self._contours[name] = self._body_of_typed(name)
            else:
                pen = Polyline(self.gs, self.tt["head"].unitsPerEm)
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

    def _body_of_horned(self, name):
        """The body of a letter with a horn (`t_horncomb`, `S_horncomb_macroncomb`): the letter alone, as its marks are left out of every
        other marked letter. The hook is drawn into the letter's outline, so this takes the base letter's contours at the same origin, after
        checking that every point of them lies inside the glyph's ink (or within 1 unit of it), so a hooked letter whose base moved or changed
        cannot pass on the base's numbers. The room the hook itself needs is held by `tests/test_horn_room.py` and the floor test."""
        base = self.contours(self.by_name(name))
        pen = Polyline(self.gs, self.tt["head"].unitsPerEm)
        self.gs[name].draw(pen)
        own = [np.array(c, dtype=float) for c in pen.contours if len(c) > 1]
        worst = max(ink_distance(point, own) for c in base for point in c)
        assert worst <= TOLERANCE, f"{name}: the base letter {self.by_name(name)} lies {worst:.1f} units outside the glyph's ink"
        return base

    def _body_of_typed(self, name):
        """The stem of a typed form drawn without components: its contour with the height and width of the stem of its base letter, where
        the form draws it (in the forms with a wide mark the stem of `ɨ` sits up to 162 units further right)."""
        pen = Polyline(self.gs, self.tt["head"].unitsPerEm)
        self.gs[name].draw(pen)
        own = [np.array(c, dtype=float) for c in pen.contours if len(c) > 1]
        stem = min(self.contours(self.by_name(name)), key=lambda c: c[:, 1].min())

        def box(c):
            return np.array([c[:, 0].max() - c[:, 0].min(), c[:, 1].min(), c[:, 1].max()])

        body = [c for c in own if np.abs(box(c) - box(stem)).max() <= 3]
        assert len(body) == 1, f"{name}: {len(body)} contours like the stem of {self.by_name(name)}"
        return body

    def gap(self, first, second, kern, cap=400.0):
        """Nearest ink between the bodies of two glyphs set side by side with this kerning."""
        return float(pair_distance({0: self.contours(first), 1: self.contours(second)}, 0, 1, self.hm[first][0] + kern, cap=cap))


# The quotes and the underscore, beside which a marked letter keeps its body gap as it does beside a letter (K24).
QUOTES = "‘“’”\"'‚„_"
QUOTE_GLYPHS = {"quoteleft", "quotedblleft", "quoteright", "quotedblright", "quotedbl", "quotesingle", "uni201A", "uni201E", "quotesinglbase", "quotedblbase", "underscore"}
# The sets that swap a letter, a quote or a mark; the figure sets of `PAIR_SETS` swap neither.
LETTER_SETS = {name: features for name, features in PAIR_SETS.items() if name not in ("cv06", "zero", "onum", "numr", "dnom", "subs", "sups", "frac", "cv06+ss03", "zero+ss03", "onum+ss03", "onum+zero+cv06", "zero+tnum", "zero+tnum+onum")}


class Bodies:
    """Body gaps of one static, each shape computed once: letters that share a body and a position share the number."""

    def __init__(self, body):
        self.body = body
        self._shapes, self._keys, self._gaps = {}, {}, {}

    def shape(self, name):
        """(key of the body drawn from its own left edge, left edge, those contours)."""
        if name not in self._shapes:
            contours = self.body.contours(name)
            left = min((c[:, 0].min() for c in contours), default=0.0)
            moved = [c - (left, 0) for c in contours]
            key = b"|".join(np.round(c, 1).tobytes() for c in moved)
            self._shapes[name] = (self._keys.setdefault(key, len(self._keys)), float(left), moved)
        return self._shapes[name]

    def placed(self, first, second, kern):
        """What the gap depends on: the two bodies and how far apart their left edges are."""
        a, b = self.shape(first), self.shape(second)
        return a[0], b[0], round(float(self.body.hm[first][0] + kern + b[1] - a[1]), 1)

    def gap(self, first, second, kern):
        key = self.placed(first, second, kern)
        if key not in self._gaps:
            right = [c + (key[2], 0) for c in self.shape(second)[2]]
            self._gaps[key] = float(fast_distance(self.shape(first)[2], right, 400.0))
        return self._gaps[key]


def marked_violations(weight, italic, sets=LETTER_SETS):
    """({(first glyph, second glyph): body gap} of the pairs with a marked glyph whose body gap is under the rule, the set of pairs measured).

    Every marked letter (a glyph with a mark component, in every form the feature sets shape) is set against every letter, quote and the
    underscore, in both orders, with the compiled kerning. It must keep the smaller of its body gap before the 0.9.0 marked-letter fit
    (`marked_pair_data`, only for the pairs that fit changed) and the body gap of the base pair, less `TOLERANCE`."""
    body = Body(static_path(weight, italic))
    bodies = Bodies(body)
    data = marked_pair_data()
    column = WEIGHTS.index(weight)
    sh = shaper(weight, italic)
    texts = list(dict.fromkeys([t for t in pair_texts(weight, italic) if is_letter(t)] + list(QUOTES)))
    default = {t: sh.shape(t) for t in texts}
    count = len(body.order)
    measured = np.zeros((count, count), dtype=bool)
    glyph_kerning = GlyphKerning(static_path(weight, italic))
    found, seen = {}, set()
    for name, features in sets.items():
        table = table_of(weight, italic, features, texts)
        gids = np.array(table.gids)
        names = [table.names[g] for g in table.gids]
        marked = np.array([body.marked(n) for n in names])
        letter = np.array([is_letter(t) for t in table.texts])
        changed = np.array([not features or len(default[t]) != 1 or default[t][0][0] != g for t, g in zip(table.texts, table.gids)])
        wanted = (marked[:, None] | marked[None, :]) & (letter[:, None] | letter[None, :]) & (changed[:, None] | changed[None, :])
        ia, ib = np.nonzero(wanted & ~measured[np.ix_(gids, gids)])
        if not len(ia):
            continue
        pairs = list(zip(ia.tolist(), ib.tolist()))
        kern = table.kerning_pairs(pairs)
        todo = []
        for (a, b), k in zip(pairs, kern):
            first, second = table.first_shaped.get((a, b), table.gids[a]), table.gids[b]
            if np.isnan(k) or measured[first, second]:
                continue  # a ligature or two texts that shape together as something else: no pair of these two glyphs
            measured[first, second] = True
            todo.append((table.names[first], table.names[second], k))
        bases = []
        for first, second, _ in todo:
            pair = []
            for n in (first, second):
                base = body.base(n)
                assert base is not None and base in body.order, f"{n} has no base glyph"
                pair.append(body.order[base])
            bases.append(tuple(pair))
        for (first, second, k), (x, y), bk in zip(todo, bases, glyph_kerning.pairs(bases)):
            seen.add((first, second))
            base_first, base_second = table.names[x], table.names[y]
            before = data.get((italic, first, second))
            if before is None and bodies.placed(first, second, k) == bodies.placed(base_first, base_second, bk):
                continue  # the same bodies in the same place
            gap = bodies.gap(first, second, k)
            need = bodies.gap(base_first, base_second, bk)
            if before is not None:
                need = min(need, before[column])
            if gap < need - TOLERANCE:
                found[(first, second)] = gap
    # pairs the source kerns, or that the fit changed, which no one feature set shapes (such as square dots on one letter only):
    # measured from their glyphs
    texts_of = {}

    def kind(n):
        if n not in texts_of:
            texts_of[n] = text_of(n, rev, body.names)
        return texts_of[n]

    rev = {n: chr(c) for n, c in glyph_codepoints(body.tt.getBestCmap()).items()}
    changed_by_fit = {(first, second) for slant, first, second in data if slant == italic}
    gone = [pair for pair in changed_by_fit if pair[0] not in body.order or pair[1] not in body.order]
    assert not gone, f"{len(gone)} pairs of the data file name a glyph the font no longer has: {gone[:10]}"
    rest = set(changed_by_fit)
    for first, second in source_pairs(italic, body.order):
        if (body.marked(first) or body.marked(second)) and all(n in QUOTE_GLYPHS or is_letter(kind(n)) for n in (first, second)) \
                and (is_letter(kind(first)) or is_letter(kind(second))):
            rest.add((first, second))
    rest = sorted(rest - seen)
    kerns = glyph_kerning.pairs([(body.order[a], body.order[b]) for a, b in rest])
    bases = [(body.order[body.base(a)], body.order[body.base(b)]) for a, b in rest]
    for (first, second), k, (x, y), bk in zip(rest, kerns, bases, glyph_kerning.pairs(bases)):
        seen.add((first, second))
        base_first, base_second = glyph_kerning.names[x], glyph_kerning.names[y]
        before = data.get((italic, first, second))
        if before is None and bodies.placed(first, second, k) == bodies.placed(base_first, base_second, bk):
            continue
        gap = bodies.gap(first, second, k)
        need = bodies.gap(base_first, base_second, bk)
        if before is not None:
            need = min(need, before[column])
        if gap < need - TOLERANCE:
            found[(first, second)] = gap
    return found, seen
