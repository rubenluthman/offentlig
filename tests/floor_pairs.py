"""The pair engine of the nearest-ink floor: every pair of a list of texts at one static, or at one location of a variable font.

A text is a unit: one or more glyphs as HarfBuzz shapes it alone (`ṛ̏` typed is a letter and a mark). Pairs are shaped in batches
(each pair followed by a space, which no pair kerns with) and measured from the glyphs, advances and offsets HarfBuzz returns
for them, so a glyph that `calt` or a contextual lookup swaps in a pair is measured as swapped. A pair in which glyphs merge
into a ligature (`fi`) is not two units and is left out; a pair that gains glyphs is an error.

Two screens can only rule out pairs that are at least the floor apart: the bounding boxes of the two units, and their ink in
horizontal bands of `STEP` units (the least and greatest x of the outline inside each band, so no ink point is missed). A pair
that passes both is measured with `ink.fast_distance` on the same polylines.
"""
import unicodedata
from functools import lru_cache

import numpy as np
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from ink import Polyline, fast_distance

LOW, HIGH, STEP = -1000, 2600, 4
BANDS = (HIGH - LOW) // STEP
FLOOR_SHARE = 0.25  # of the `oo` distance
BATCH = 5000  # pairs shaped in one buffer
SCREEN = 4000  # pairs of the band screen at a time


class Font:
    """One static font, or one location (`wght`, in user coordinates) of a variable font: shaping and outlines."""

    def __init__(self, path, wght=None):
        self.path, self.wght = path, wght
        tt = TTFont(path)
        self.order = tt.getGlyphOrder()
        self.cmap = tt.getBestCmap()
        self.glyph_set = tt.getGlyphSet(location={"wght": wght} if wght else None)
        self.hb = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
        if wght:
            self.hb.set_variations({"wght": wght})
        self._contours = {}
        self._floor = None

    def contours(self, gid):
        """The outline of a glyph as arrays of points (units per em is 2000)."""
        if gid not in self._contours:
            pen = Polyline(self.glyph_set)
            self.glyph_set[self.order[gid]].draw(pen)
            self._contours[gid] = [np.array(c, dtype=float) for c in pen.contours if len(c) > 1]
        return self._contours[gid]

    def buffer(self, text, features):
        """`text` shaped as Latin text. Guessed from a whole batch, the script follows its first letter, and a Greek one would
        leave the typed marks of every pair after it unplaced."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.direction, buf.script, buf.language = "ltr", "Latn", "en"
        hb.shape(self.hb, buf, features)
        return buf

    def shape(self, text, features=None):
        """[(glyph id, x advance, x offset, y offset)] with kerning on."""
        buf = self.buffer(text, dict(features or {}, kern=True))
        return [(i.codepoint, p.x_advance, p.x_offset, p.y_offset) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

    def floor(self):
        """A quarter of the nearest-ink distance of `oo`, kerning on."""
        if self._floor is None:
            (g1, advance, _, _), (g2, _, _, _) = self.shape("oo")
            right = [c + (advance, 0) for c in self.contours(g2)]
            self._floor = FLOOR_SHARE * fast_distance(self.contours(g1), right, cap=300.0)
        return self._floor


def bands(contours):
    """(greatest x, least x) of the outline within each band of `STEP` units; -inf and inf where it has no ink."""
    hi, lo = np.full(BANDS, -np.inf), np.full(BANDS, np.inf)
    if not contours:
        return hi, lo
    a = np.concatenate([c[:-1] for c in contours])
    b = np.concatenate([c[1:] for c in contours])
    y_lo, y_hi = np.minimum(a[:, 1], b[:, 1]), np.maximum(a[:, 1], b[:, 1])
    assert y_lo.min() >= LOW and y_hi.max() < HIGH, "ink outside the bands: raise LOW or HIGH"
    first = ((y_lo - LOW) // STEP).astype(int)
    count = ((y_hi - LOW) // STEP).astype(int) - first + 1
    seg = np.repeat(np.arange(len(a)), count)
    band = first[seg] + np.arange(count.sum()) - np.repeat(np.cumsum(count) - count, count)
    # the part of the segment inside the band, from its x at the lowest and highest y it has there
    dy = b[seg, 1] - a[seg, 1]
    flat = dy == 0
    xs = []
    for y in (np.maximum(y_lo[seg], LOW + band * STEP), np.minimum(y_hi[seg], LOW + (band + 1) * STEP)):
        t = np.where(flat, 0.0, (y - a[seg, 1]) / np.where(flat, 1.0, dy))
        xs.append(a[seg, 0] + np.clip(t, 0, 1) * (b[seg, 0] - a[seg, 0]))
    xs.append(np.where(flat, b[seg, 0], xs[0]))  # a horizontal segment: both ends
    for x in xs:
        np.maximum.at(hi, band, x)
        np.minimum.at(lo, band, x)
    return hi, lo


def reach(lo, floor):
    """For each band: the least x offset the ink of a left neighbor may have before the pair can be closer than `floor`.
    `lo` (units x bands) is the least x of the right unit; ink `k` bands apart is at least `(k - 1) * STEP` apart in y."""
    out = np.full_like(lo, np.inf)
    k = 0
    while max(0, k - 1) * STEP < floor:
        width = np.sqrt(floor**2 - (max(0, k - 1) * STEP) ** 2)
        shifted = lo - width
        np.minimum(out[:, k:], shifted[:, : BANDS - k], out=out[:, k:])
        np.minimum(out[:, : BANDS - k], shifted[:, k:], out=out[:, : BANDS - k])
        k += 1
    return out


class Units:
    """The texts of one font under one feature set, each shaped alone."""

    def __init__(self, font, texts, features=None):
        self.font = font
        self.features = dict(features or {}, kern=True)
        self.texts = list(texts)
        self.index = {t: i for i, t in enumerate(self.texts)}
        assert len(self.index) == len(self.texts), "a text twice"
        self.keys, self.advance = [], []
        for text in self.texts:
            shaped = font.shape(text, features)
            assert shaped and all(g[0] for g in shaped), f"{text!r} does not shape: {shaped}"
            key, pen = [], 0
            for gid, x_advance, x_offset, y_offset in shaped:
                key.append((gid, pen + x_offset, y_offset))
                pen += x_advance
            self.keys.append(tuple(key))
            self.advance.append(pen)
        self.length = np.array([len(k) for k in self.keys])
        self.start = np.concatenate([[0], np.cumsum(self.length)[:-1]]).astype(int)
        self.flat = np.array([g for k in self.keys for g in k], dtype=np.int64)  # (glyph id, x, y) of every unit in a row
        # the shapes measured: the units first, then any other shape a unit takes inside a pair
        self.shapes = list(self.keys)
        self.shape_id = {}
        for i, key in enumerate(self.keys):
            self.shape_id.setdefault(key, i)

    def _shape_of(self, key):
        if key not in self.shape_id:
            self.shape_id[key] = len(self.shapes)
            self.shapes.append(key)
        return self.shape_id[key]

    def shaped_pairs(self, left, right):
        """(left, right, left shape, right shape, x of the right unit) for the pairs of unit indexes `left[n], right[n]`
        that shape to two units; the shapes index `self.shapes`."""
        text_length = np.array([len(t) for t in self.texts])
        out = []
        for at in range(0, len(left), BATCH):
            a, b = left[at : at + BATCH], right[at : at + BATCH]
            n = len(a)
            la, lb = text_length[a], text_length[b]
            offsets = np.concatenate([[0], np.cumsum(la + lb + 1)])
            text = "".join(f"{self.texts[i]}{self.texts[j]} " for i, j in zip(a, b))
            buf = self.font.buffer(text, self.features)
            infos, positions = buf.glyph_infos, buf.glyph_positions
            total = len(infos)
            gid = np.fromiter((i.codepoint for i in infos), np.int64, total)
            cluster = np.fromiter((i.cluster for i in infos), np.int64, total)
            x_advance = np.fromiter((p.x_advance for p in positions), np.int64, total)
            x_offset = np.fromiter((p.x_offset for p in positions), np.int64, total)
            y_offset = np.fromiter((p.y_offset for p in positions), np.int64, total)
            pair = np.searchsorted(offsets, cluster, "right") - 1
            side = (cluster >= offsets[pair] + la[pair]).astype(int) + (cluster >= offsets[pair] + la[pair] + lb[pair])
            group = pair * 3 + side
            assert (np.diff(group) >= 0).all(), "glyphs left their order"
            count = np.bincount(group, minlength=3 * n).reshape(n, 3)
            first = np.concatenate([[0], np.cumsum(count.ravel())[:-1]]).reshape(n, 3)
            want_a, want_b = self.length[a], self.length[b]
            whole = (count[:, 0] == want_a) & (count[:, 1] == want_b)
            merged = ~whole & (count[:, 0] + count[:, 1] < want_a + want_b)
            odd = np.nonzero(~whole & ~merged)[0]
            assert not len(odd), "pairs that are not two units and not a ligature: " + repr(
                [self.texts[a[i]] + self.texts[b[i]] for i in odd[:10]])
            # x of every glyph relative to the first pen position of its side
            pen = np.concatenate([[0], np.cumsum(x_advance)])
            x = pen[:-1] - pen[first.ravel()[group]] + x_offset
            origin_b = pen[first[:, 1]] - pen[first[:, 0]]
            index = np.nonzero(whole)[0]
            shapes = []
            for s, units in ((0, a), (1, b)):
                length = self.length[units[index]]
                rows = np.repeat(first[index, s], length) + np.arange(length.sum()) - np.repeat(np.cumsum(length) - length, length)
                expect = self.flat[np.repeat(self.start[units[index]], length) + rows - np.repeat(first[index, s], length)]
                differs = (gid[rows] != expect[:, 0]) | (x[rows] != expect[:, 1]) | (y_offset[rows] != expect[:, 2])
                ids = np.array(units[index], dtype=int)
                owner = np.repeat(np.arange(len(index)), length)
                for i in np.unique(owner[differs]):
                    start = first[index[i], s]
                    ids[i] = self._shape_of(tuple((int(gid[r]), int(x[r]), int(y_offset[r])) for r in range(start, start + self.length[units[index[i]]])))
                shapes.append(ids)
            out.append((np.asarray(a)[index], np.asarray(b)[index], shapes[0], shapes[1], origin_b[index].astype(float)))
        if not out:
            empty = np.zeros(0, int)
            return empty, empty, empty, empty, np.zeros(0)
        return tuple(np.concatenate(part) for part in zip(*out))

    def contours(self, shape):
        return [c + (x, y) for gid, x, y in self.shapes[shape] for c in self.font.contours(gid)]

    def below(self, left, right, floor=None):
        """[(left unit, right unit, nearest-ink distance, left shape, right shape)] of the pairs closer than `floor`."""
        floor = self.font.floor() if floor is None else floor
        a, b, sa, sb, offset = self.shaped_pairs(np.asarray(left, dtype=int), np.asarray(right, dtype=int))
        if not len(a):
            return []
        used = np.unique(np.concatenate([sa, sb]))
        row = np.full(len(self.shapes), -1)
        row[used] = np.arange(len(used))
        contours = [self.contours(s) for s in used]
        box = np.full((len(used), 4), np.nan)
        hi, lo = np.empty((len(used), BANDS)), np.empty((len(used), BANDS))
        for n, c in enumerate(contours):
            if c:
                points = np.concatenate(c)
                box[n] = [*points.min(axis=0), *points.max(axis=0)]
            hi[n], lo[n] = bands(c)
        ra, rb = row[sa], row[sb]
        gap_x = np.maximum(0.0, np.maximum(box[rb, 0] + offset - box[ra, 2], box[ra, 0] - box[rb, 2] - offset))
        gap_y = np.maximum(0.0, np.maximum(box[rb, 1] - box[ra, 3], box[ra, 1] - box[rb, 3]))
        near = np.nonzero(gap_x**2 + gap_y**2 < floor**2)[0]  # NaN (a unit without ink) is never near
        right_reach = reach(lo, floor)
        found = []
        for at in range(0, len(near), SCREEN):
            part = near[at : at + SCREEN]
            clear = (right_reach[rb[part]] - hi[ra[part]]).min(axis=1) + offset[part]
            for n in part[clear < 0]:
                d = fast_distance(contours[ra[n]], [c + (offset[n], 0) for c in contours[rb[n]]], cap=floor + 1)
                if d < floor:
                    found.append((int(a[n]), int(b[n]), float(d), int(sa[n]), int(sb[n])))
        return found


def all_pairs(n):
    return np.repeat(np.arange(n), n), np.tile(np.arange(n), n)


def changed_pairs(n, changed):
    """Every pair of `n` units with a changed unit on either side."""
    changed = np.asarray(sorted(changed), dtype=int)
    same = np.setdiff1d(np.arange(n), changed)
    return (np.concatenate([np.repeat(changed, n), np.repeat(same, len(changed))]),
            np.concatenate([np.tile(np.arange(n), len(changed)), np.tile(changed, len(same))]))


@lru_cache(maxsize=None)
def encoded_characters(path):
    """Every encoded letter, figure, punctuation mark and symbol (superscripts, fractions and modifier letters included);
    spaces, format characters and combining marks are left out."""
    return [chr(c) for c in sorted(TTFont(path).getBestCmap()) if c > 32 and unicodedata.category(chr(c))[0] in "LNPS"]
