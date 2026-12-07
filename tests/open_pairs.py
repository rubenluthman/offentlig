"""How far kerning opens a pair, as a share of a word space (K24).

The white of a pair is the narrowest white between the ink of the first glyph and the ink of the second over the heights both inks share,
with the pair's kerning. A word space is the white in `i i` at y = 250 (the x-height band). A pair of two letters that words of some
language put side by side (`tests/data/word-pairs.tsv.xz`, from `scripts/write_word_pairs.py`) is a real-word pair, limit 50 % of a word
space; any other pair is artificial, limit 80 %. A pair of a lowercase letter before a capital counts as real only with 10 such words,
other letter pairs with 3. A pair of two non-letters is real when both are digits, punctuation or currency signs. A quote mark or the
underscore is measured only where the other glyph faces 80 % of its height.
"""
import collections
import io
import itertools
import json
import lzma
import plistlib
import unicodedata as ud
from functools import lru_cache

import numpy as np
import uharfbuzz as hb
from fontTools import agl
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

from conftest import ROOT, static_path
from feature_pairs import ALTERNATE_SETS
from pairs import PairTable, glyph_codepoints
from test_accent_pairs import encoded_texts
from test_ink_floor import DOUBLE_GRAVE, FEATURE_SETS as FLOOR_SETS, TOP_MARKS, TYPED_BASES, TYPED_CAPITALS, glyph_contours
from test_spacing import Shaper
from test_typed_accent_kerning import CAPS, SCOPE

REAL_LIMIT, ART_LIMIT = 0.5, 0.8
PLAIN = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
OPEN = set("([{“‘„‚«‹\"'¿¡-‐–—/*#@0123456789")
CLOSE = set(")]}”’»›\"'.,:;!?…-‐–—/*%0123456789")
SOURCES = ROOT / "sources"
# Quote marks and the underscore have no ink at the x-height (the quotes sit above it, the underscore below), so they are measured only
# where the other glyph's ink faces most of their height (K24).
FACING = 0.8
ORDINARY_WORDS, CAPITAL_WORDS = 3, 10  # words with a letter pair that make it real: any pair, and a lowercase letter before a capital
WORD_PAIRS = ROOT / "tests" / "data" / "word-pairs.tsv.xz"
NO_INK_AT_X_HEIGHT = {"quoteleft", "quotedblleft", "quoteright", "quotedblright", "quotesingle", "quotedbl", "underscore"}


def has_no_ink_at_x_height(name):
    """True for a quote mark above the x-height or the underscore, with any `.ss03` or `.case` suffix."""
    return name.split(".")[0] in NO_INK_AT_X_HEIGHT


@lru_cache(maxsize=None)
def language_data():
    """{letter: ids of the Latin-script languages whose exemplar characters hold it}."""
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
    return who


@lru_cache(maxsize=None)
def word_pairs():
    """{(first letter, second letter): the most words one language has with the two side by side}, letters with their combining marks."""
    rows = {}
    for line in lzma.decompress(WORD_PAIRS.read_bytes()).decode("utf-8").splitlines():
        if not line.startswith("#"):
            first, second, best, _ = line.split("\t")
            rows[(first, second)] = int(best)
    return rows


def letters_of(text):
    """The letters of `text` (NFC), each with its combining marks."""
    out = []
    for ch in ud.normalize("NFC", text):
        if ud.category(ch) == "Mn" and out:
            out[-1] += ch
        else:
            out.append(ch)
    return out


def languages_of(text):
    who = language_data()
    if text in who:
        return who[text]
    return who.get(text.lower(), set()) | who.get(text.upper(), set())


def is_letter(text):
    return bool(text) and ud.category(text[0])[0] == "L" and ud.category(text[0]) != "Lm"


def is_real_pair(first, second):
    """True when the two characters stand side by side in writing: two letters in the words of a language, a letter beside punctuation where
    the mark touches words on that side, two digits, punctuation marks or currency signs."""
    if is_letter(first) and is_letter(second):
        lower_before_capital = first == first.lower() != first.upper() and second == second.upper() != second.lower()
        words = word_pairs().get((letters_of(first)[-1], letters_of(second)[0]), 0)
        return words >= (CAPITAL_WORDS if lower_before_capital else ORDINARY_WORDS)
    if is_letter(first) or is_letter(second):
        # the letter that faces the mark: the last of a ligature before it, the first of one after it
        letter, other, side = (letters_of(first)[-1], second, CLOSE) if is_letter(first) else (letters_of(second)[0], first, OPEN)
        return bool(languages_of(letter)) and bool(other) and all(ch in side for ch in other)
    return all(ud.category(t[0]) in ("Nd", "Sc") or ud.category(t[0])[0] == "P" for t in (first, second))


def xs_at(contours, y):
    out = []
    for c in contours:
        pts = np.vstack([c, c[:1]])
        y1, y2 = pts[:-1, 1], pts[1:, 1]
        m = (y1 - y) * (y2 - y) < 0
        x1, x2 = pts[:-1, 0][m], pts[1:, 0][m]
        out.extend(x1 + (y - y1[m]) * (x2 - x1) / (y2[m] - y1[m]))
    return out


@lru_cache(maxsize=1)
def shaper(weight, italic):
    """The `Shaper` of one static, only the last one kept: the shapers of `test_spacing.shaper` stay for the whole run, and the measures
    here read the outline rows of most glyphs of 18 statics."""
    return Shaper(static_path(weight, italic))


class Font:
    """One built static: the white of a pair and the word space."""

    def __init__(self, path, shaper=None):
        """`shaper`: a `Shaper` of the same font to share, so the outline rows of a glyph are measured once."""
        self.shaper = shaper or Shaper(path)
        self.tt = TTFont(path)
        self.order = {n: k for k, n in enumerate(self.tt.getGlyphOrder())}
        self.hm = self.tt["hmtx"].metrics
        self.cmap = self.tt.getBestCmap()
        self.rev = {n: chr(c) for n, c in glyph_codepoints(self.cmap).items()}
        self.contours, _ = glyph_contours.__wrapped__(path)  # uncached: 18 statics would fill a test worker
        i, space = self.cmap[ord("i")], self.cmap[ord(" ")]
        self.word = self.white(i, i, self.hm[i][0] + self.hm[space][0], True)[0]

    def white(self, a, b, offset, letters):
        ca, cb = self.contours[self.order[a]], self.contours[self.order[b]]
        xa, xb = xs_at(ca, 250.0), xs_at(cb, 250.0)
        if xa and xb and letters:
            return min(xb) + offset - max(xa), True
        # the 4-unit rows of the other pair measures: fewer rows miss the narrowest one and read the pair as more open
        return self.narrowest(a, b, offset), False

    def narrowest(self, a, b, offset):
        """The narrowest white between the two glyphs over the heights both occupy (4-unit rows), None where they share none."""
        left, right = self.shaper.spans(self.order[a]), self.shaper.spans(self.order[b])
        smallest = ((offset + right.lo) - left.hi).min()  # inf on a row that either glyph does not occupy
        return None if smallest == np.inf else float(smallest)

    def measurable(self, a, b):
        """False for a pair with a quote mark or the underscore whose height the other glyph faces less than `FACING`."""
        if not (has_no_ink_at_x_height(a) or has_no_ink_at_x_height(b)):
            return True
        left, right = self.shaper.spans(self.order[a]), self.shaper.spans(self.order[b])
        inked_a, inked_b = np.isfinite(left.hi), np.isfinite(right.lo)
        mark = inked_a if has_no_ink_at_x_height(a) else inked_b
        return (inked_a & inked_b).sum() >= FACING * max(mark.sum(), 1)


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


def base_name(font, name, text, last=False):
    """The glyph of the same letter without accents, keeping the alternates the plain letter has (`I.cv05`). A ligature stands for the letter
    that faces the neighbor: its first letter, or its last with `last` (the first glyph of a pair)."""
    if not is_letter(text):
        return name
    base = ud.normalize("NFD", letters_of(text)[-1 if last else 0])[0]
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


# The feature sets the pair measures run over: each alternate and the combinations of `feature_pairs.py`, the square dots, and the
# small figures. A pair of glyphs is measured once, the first time a set shapes it.
PAIR_SETS = {"default": {}, "ss03": {"ss03": True}, **ALTERNATE_SETS, "alternates": FLOOR_SETS["alternates"], "letters": FLOOR_SETS["letters"],
             **{f: {f: True} for f in ("numr", "dnom", "subs", "sups", "frac")},
             # `case` swaps the backslash, so the slashed tabular zeros meet the plain backslash only without it
             "zero+tnum": {"zero": True, "tnum": True}, "zero+tnum+onum": {"zero": True, "tnum": True, "onum": True},
             # the combinations of every alternate hold `tnum`, which hides the proportional figures that meet the other alternates there
             **{f"{name}, proportional": {f: v for f, v in ALTERNATE_SETS[name].items() if f != "tnum"} for name in ("all", "all, lining figures")}}


def pair_texts(weight, italic):
    """Every encoded letter, digit, punctuation mark and symbol, and the typed forms that shape to one glyph: `ị ɨ į ı` with a top mark,
    `i̇` with a top mark or U+030F, and the typed bases and capitals with U+030F."""
    typed = ["i\u0307" + m for m in TOP_MARKS + DOUBLE_GRAVE] + [b + DOUBLE_GRAVE for b in TYPED_BASES] + list(TYPED_CAPITALS)
    return list(dict.fromkeys(encoded_texts(weight, italic) + typed))


def table_of(weight, italic, features, texts):
    """A `PairTable` of the texts with `features`. `PairTable` fails on a text that does not shape alone to one glyph: no feature set may
    split a typed form, so none can leave the measure."""
    return PairTable(static_path(weight, italic), features, texts, shaper=shaper(weight, italic))


class GlyphKerning:
    """The compiled kerning (GPOS, shaped with HarfBuzz) of any two glyphs, also of two that no text shapes together, such as the base
    pair of a marked pair: a copy of the font in memory encodes every glyph in the private use area, and substitution is off."""

    START = 0xF0000
    OFF = {"ccmp": False, "locl": False, "calt": False, "rclt": False, "liga": False, "clig": False}

    def __init__(self, path):
        tt = TTFont(path)
        order = tt.getGlyphOrder()
        table = CmapSubtable.newSubtable(12)
        table.platformID, table.platEncID, table.language = 3, 10, 0
        table.cmap = dict(tt.getBestCmap())
        table.cmap.update({self.START + gid: name for gid, name in enumerate(order)})
        tt["cmap"].tables = [table]
        data = io.BytesIO()
        tt.save(data)
        self.font = hb.Font(hb.Face(hb.Blob(data.getvalue())))
        self.names = order
        self.advance = [tt["hmtx"][name][0] for name in order]

    def pairs(self, pairs, chunk=2000):
        """The kerning of the first glyph of each (first, second) pair of glyph ids."""
        out = []
        for start in range(0, len(pairs), chunk):
            part = pairs[start : start + chunk]
            buf = hb.Buffer()
            buf.add_codepoints([c for a, b in part for c in (self.START + a, self.START + b, 32)])
            buf.direction, buf.script, buf.language = "ltr", "Latn", "en"
            hb.shape(self.font, buf, dict(self.OFF, kern=True))
            infos, positions = buf.glyph_infos, buf.glyph_positions
            assert len(infos) == 3 * len(part)
            for n, (a, b) in enumerate(part):
                assert (infos[3 * n].codepoint, infos[3 * n + 1].codepoint) == (a, b)
                out.append(positions[3 * n].x_advance - self.advance[a])
        return out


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


class Measure:
    """The white of every pair of glyphs of one static that is wider than its word-space limit (K24), as `over`:
    {(first glyph name, second glyph name): white in units}. The kerning is the compiled GPOS as HarfBuzz shapes it. `measured` holds the
    glyph id pairs seen."""

    def __init__(self, weight, italic, sets=PAIR_SETS):
        self.font = Font(static_path(weight, italic), shaper(weight, italic))
        self.names = plistlib.loads((SOURCES / "OffentligSans-Regular.ufo" / "lib.plist").read_bytes())["public.postscriptNames"]
        count = len(self.font.order)
        self.measured = np.zeros((count, count), dtype=bool)
        self.over = {}
        texts = pair_texts(weight, italic)
        sh = shaper(weight, italic)
        default = {t: sh.shape(t) for t in texts}
        for name, features in sets.items():
            table = table_of(weight, italic, features, texts)
            n = len(table.texts)
            if not features:
                everything = np.arange(n)
                for start in range(0, n, 100):  # a block of first glyphs at a time keeps a test worker small
                    left = everything[start : start + 100]
                    kern = table.kerning(left, everything)
                    gap = table.gaps(left, everything, kern)
                    ia, ib = np.repeat(left, n), np.tile(everything, len(left))
                    self._add(table, ia, ib, kern.ravel(), gap.ravel())
                continue
            changed = np.array([len(default[t]) != 1 or default[t][0][0] != g for t, g in zip(table.texts, table.gids)])
            gids = np.array(table.gids)
            ia, ib = np.nonzero((changed[:, None] | changed[None, :]) & ~self.measured[np.ix_(gids, gids)])
            self._pairs(table, ia, ib)
        self._helper_sequences(weight, italic)
        self._kerned(weight, italic)

    def _kerned(self, weight, italic):
        """The pairs the source kerns apart that no pair text shaped, measured from their glyphs."""
        font = self.font
        rest = [(font.order[a], font.order[b]) for a, b in source_pairs(italic, font.order)]
        rest = [(a, b) for a, b in rest if not self.measured[a, b]]
        kerning = GlyphKerning(static_path(weight, italic)).pairs(rest)
        rest = [(pair, k) for pair, k in zip(rest, kerning) if k > 0]
        if not rest:
            return
        first, second = np.array([a for (a, _), _ in rest]), np.array([b for (_, b), _ in rest])
        kern = np.array([k for _, k in rest], dtype=float)
        sh = shaper(weight, italic)
        rows = {int(g): sh.spans(int(g)) for g in np.unique(np.concatenate([first, second]))}
        advance = np.array([font.hm[font.tt.getGlyphName(g)][0] for g in first], dtype=float)
        gap = np.empty(len(rest))
        for start in range(0, len(rest), 5000):
            part = slice(start, start + 5000)
            gap[part] = (np.array([rows[int(g)].lo for g in second[part]]) - np.array([rows[int(g)].hi for g in first[part]])).min(axis=1)
        gap = gap + advance + kern
        names = [font.tt.getGlyphName(g) for g in range(len(font.order))]
        self.measured[first, second] = True
        white = gap
        for k in np.nonzero(np.isfinite(white) & (white > REAL_LIMIT * font.word))[0]:
            a, b = names[first[k]], names[second[k]]
            if not font.measurable(a, b):
                continue
            t1, t2 = text_of(a, font.rev, self.names), text_of(b, font.rev, self.names)
            if t1 is None or t2 is None:
                continue
            if white[k] > (REAL_LIMIT if is_real_pair(t1, t2) else ART_LIMIT) * font.word:
                self.over[(a, b)] = float(white[k])

    def _pairs(self, table, ia, ib):
        pairs = list(zip(ia.tolist(), ib.tolist()))
        if not pairs:
            return
        kern = np.array(table.kerning_pairs(pairs))
        self._add(table, ia, ib, kern, np.array(table.gaps_pairs(pairs, kern)))

    def _add(self, table, ia, ib, kern, gap):
        """Record the pairs (`ia`, `ib`: rows of `table`) with their kerning and narrowest row gap (NaN kerning: not two glyphs)."""
        gids = np.array(table.gids)
        first, second = gids[ia], gids[ib]
        if table.first_shaped:  # `calt` or `rclt` swapped the first glyph
            where = {(a, b): g for (a, b), g in table.first_shaped.items()}
            first = np.array([where.get((a, b), g) for a, b, g in zip(ia.tolist(), ib.tolist(), first.tolist())])
        advance = np.array([self.font.hm[table.names[g]][0] for g in first], dtype=float)
        white = gap  # the narrowest white of the heights the two glyphs share
        shaped = ~np.isnan(kern)
        new = shaped & ~self.measured[first, second]
        self.measured[first[shaped], second[shaped]] = True
        for k in np.nonzero(new & np.isfinite(white) & (white > REAL_LIMIT * self.font.word))[0]:
            a, b = table.names[first[k]], table.names[second[k]]
            if (a, b) in self.over or not self.font.measurable(a, b):
                continue
            t1 = text_of(a, self.font.rev, self.names) or table.texts[ia[k]]
            t2 = text_of(b, self.font.rev, self.names) or table.texts[ib[k]]
            limit = REAL_LIMIT if is_real_pair(t1, t2) else ART_LIMIT
            if white[k] > limit * self.font.word:
                self.over[(a, b)] = float(white[k])

    def _helper_sequences(self, weight, italic):
        """The helper capitals that `rclt` puts before a typed accent that does not compose (`T.tk01` and the others) with the base after them."""
        sh = shaper(weight, italic)
        for features in ({}, {"cv04": True}, {"ss03": True}):
            for text in (c + s for s in SCOPE for c in CAPS):
                shaped = sh.shape(text, features)
                if len(shaped) < 3:
                    continue  # composed: the pair texts hold it
                (first, advance), (second, _) = shaped[0], shaped[1]
                if self.measured[first, second]:
                    continue
                self.measured[first, second] = True
                a, b = self.font.tt.getGlyphName(first), self.font.tt.getGlyphName(second)
                t1, t2 = text_of(a, self.font.rev, self.names), text_of(b, self.font.rev, self.names)
                assert t1 and t2, f"{a} {b}: no text"
                white = self.font.narrowest(a, b, advance)
                limit = REAL_LIMIT if is_real_pair(t1, t2) else ART_LIMIT
                if white is not None and white > limit * self.font.word:
                    self.over[(a, b)] = float(white)


def _lines(path, only=None):
    """(static, {(first glyph, second glyph): value}) for each line of a baseline file, or for the static `only`. A line holds one static:
    its name, a tab, and per first glyph each value with the second glyphs that have it."""
    with lzma.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            static, text = line.split("\t", 1)
            if only is None or static == only:
                yield static, {(first, second): int(value) for first, values in json.loads(text).items()
                               for value, seconds in values.items() for second in seconds.split(" ")}


def load_baseline(path):
    """{static: {(first glyph, second glyph): value}} of a whole file that `scripts/write_pair_baselines.py` wrote. The word-space list of all
    statics takes about 0.7 GB, so a test reads one static with `load_listed`."""
    return dict(_lines(path))


def load_listed(path, static):
    """The listed pairs of one static."""
    return next((pairs for _, pairs in _lines(path, static)), {})


def file_counts(path):
    """{static: number of listed pairs}, one static in memory at a time."""
    return {static: len(pairs) for static, pairs in _lines(path)}


def dump_baseline(path, listed):
    """Write {static: {(first, second): int value}} to `path`, byte for byte the same for the same content."""
    lines = []
    for static in sorted(listed):
        grouped = collections.defaultdict(lambda: collections.defaultdict(list))
        for (first, second), value in listed[static].items():
            grouped[first][value].append(second)
        data = {first: {str(v): " ".join(sorted(s)) for v, s in sorted(values.items())} for first, values in sorted(grouped.items())}
        lines.append(f"{static}\t{json.dumps(data, separators=(',', ':'))}\n")
    path.write_bytes(lzma.compress("".join(lines).encode("utf-8"), preset=9))


DATA = ROOT / "tests" / "data"
LIMIT_BASELINE = DATA / "limit-baseline.tsv.xz"
MARKED_BASELINE = DATA / "marked-letter-baseline.tsv.xz"
OVERKERNED_BASELINE = DATA / "overkerned-baseline.tsv.xz"
# How many pairs each baseline lists per static, and the reason of every run that added pairs or made listed ones worse: readable in a diff.
BASELINE_COUNTS = DATA / "pair-baseline-counts.tsv"
COUNTS_HEADER = ("# Pairs listed in limit-baseline.tsv.xz and marked-letter-baseline.tsv.xz: list, static, pairs. Written by scripts/write_pair_baselines.py.\n"
                 "# An `accepted` line records a run that added pairs or made listed ones worse.\n")
BASELINE_SLACK = 1.0  # units a listed pair may get worse before the test fails


def baseline_counts(listed):
    return {static: len(pairs) for static, pairs in sorted(listed.items())}


def read_counts():
    """(the `accepted` lines, {list: {static: pairs}}) of the counts file."""
    accepted, counts = [], collections.defaultdict(dict)
    if BASELINE_COUNTS.exists():
        for line in BASELINE_COUNTS.read_text(encoding="utf-8").splitlines():
            if line.startswith("accepted\t"):
                accepted.append(line)
            elif line and not line.startswith("#"):
                kind, static, pairs = line.split("\t")
                counts[kind][static] = int(pairs)
    return accepted, dict(counts)


def write_counts(accepted, counts):
    lines = accepted + [f"{kind}\t{static}\t{pairs}" for kind in sorted(counts) for static, pairs in sorted(counts[kind].items())]
    BASELINE_COUNTS.write_text(COUNTS_HEADER + "".join(line + "\n" for line in lines), encoding="utf-8")


def against_baseline(found, listed, worse):
    """(pairs of `found` that are not listed or worse than listed by more than the slack, listed pairs that no longer fail). `worse` is
    1 where a larger value is worse (a white) and -1 where a smaller one is (a gap)."""
    new = sorted(((pair, value) for pair, value in found.items() if pair not in listed or worse * (value - listed[pair]) > BASELINE_SLACK),
                 key=lambda item: -worse * item[1])
    return new, sorted(set(listed) - set(found))


def baseline_failure(kind, found, listed, worse):
    """The failure message for one static against its baseline, empty when the static holds."""
    new, gone = against_baseline(found, listed, worse)
    lines = []
    if new:
        shown = "; ".join(f"{a} {b} {value:.0f} (listed {listed.get((a, b), 'not at all')})" for (a, b), value in new[:10])
        lines.append(f"{len(new)} pairs not in the baseline or worse than listed: {shown}")
    if gone:
        lines.append(f"{len(gone)} listed pairs no longer fail, so the list must shrink (`scripts/write_pair_baselines.py {kind}`): "
                     + "; ".join(f"{a} {b}" for a, b in gone[:10]))
    return "\n".join(lines)
