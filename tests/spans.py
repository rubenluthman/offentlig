"""HarfBuzz shaping at one font file, and the ink of its glyphs on a 4-unit grid of rows."""
from functools import lru_cache

import numpy as np
import uharfbuzz as hb
from fontTools.pens.basePen import BasePen

from conftest import static_path

SPAN_LOW, SPAN_HIGH = -500, 2400


class Spans:
    """The ink of one glyph on the rows of a 4-unit grid, as two float arrays (a dict per glyph took 90 MB per font):
    `lo` and `hi` hold the leftmost and rightmost x of each row, `inf` and `-inf` where the glyph has no ink. It reads like
    the `{y: (lo, hi)}` dict it replaces."""

    def __init__(self, rows, low, step):
        size = len(range(SPAN_LOW, SPAN_HIGH, step))
        self.low, self.step = low, step
        self.lo, self.hi = np.full(size, np.inf), np.full(size, -np.inf)
        for y, (lo, hi) in rows.items():
            k = int((y - low) // step)
            self.lo[k], self.hi[k] = lo, hi

    def _rows(self):
        return np.nonzero(self.lo != np.inf)[0]

    def __iter__(self):
        return (int(self.low + k * self.step) for k in self._rows())

    def __len__(self):
        return len(self._rows())

    def __contains__(self, y):
        k = int((y - self.low) // self.step)
        return 0 <= k < len(self.lo) and self.lo[k] != np.inf

    def __getitem__(self, y):
        if y not in self:
            raise KeyError(y)
        k = int((y - self.low) // self.step)
        return float(self.lo[k]), float(self.hi[k])

    def items(self):
        return ((y, self[y]) for y in self)


class Shaper:
    """HarfBuzz at one font file: kerning values and the horizontal ink gap between the two glyphs of a pair."""

    STEP = 4

    def __init__(self, path):
        self.path = path
        self.font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
        self.rows = {}

    def shape(self, text, features=None, kern=True):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf, dict(features or {}, kern=kern))
        return [(i.codepoint, p.x_advance) for i, p in zip(buf.glyph_infos, buf.glyph_positions)]

    def kern(self, text, features=None):
        with_kern = self.shape(text, features)
        without = self.shape(text, features, kern=False)
        assert len(with_kern) == len(without) == 2, text
        return with_kern[0][1] - without[0][1]

    def spans(self, gid):
        """The ink of one glyph as `Spans`: its leftmost and rightmost x on each row of the 4-unit grid."""
        if gid not in self.rows:
            points = []

            class Pen(BasePen):
                def _moveTo(self, p):
                    points.append([p])

                def _lineTo(self, p):
                    points[-1].append(p)

                def _curveToOne(self, a, b, c):
                    x0, y0 = points[-1][-1]
                    for i in range(1, 9):
                        t = i / 8
                        u = 1 - t
                        points[-1].append(
                            (
                                u**3 * x0 + 3 * u * u * t * a[0] + 3 * u * t * t * b[0] + t**3 * c[0],
                                u**3 * y0 + 3 * u * u * t * a[1] + 3 * u * t * t * b[1] + t**3 * c[1],
                            )
                        )

                def _qCurveToOne(self, a, c):
                    x0, y0 = points[-1][-1]
                    for i in range(1, 9):
                        t = i / 8
                        u = 1 - t
                        points[-1].append(
                            (u * u * x0 + 2 * u * t * a[0] + t * t * c[0], u * u * y0 + 2 * u * t * a[1] + t * t * c[1])
                        )

                def _closePath(self):
                    pass

            self.font.draw_glyph_with_pen(gid, Pen(None))
            low, high, step = SPAN_LOW, SPAN_HIGH, self.STEP
            rows = {}
            for contour in points:
                for k, (x0, y0) in enumerate(contour):
                    x1, y1 = contour[(k + 1) % len(contour)]
                    if y0 == y1:
                        continue
                    lo, hi = (y0, y1) if y0 < y1 else (y1, y0)
                    # rows y with lo <= y < hi, on the grid low + n * step
                    first = max(0, -((low - lo) // step) if lo > low else 0)
                    y = low + first * step
                    while y < hi and y < high:
                        if y >= lo:
                            x = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
                            span = rows.get(y)
                            rows[y] = (x, x) if span is None else (min(span[0], x), max(span[1], x))
                        y += step
            self.rows[gid] = Spans(rows, low, step)
        return self.rows[gid]

    def gap(self, text, features=None):
        """Smallest horizontal distance between the ink of the first and the second glyph, over the rows both occupy. A text that does
        not shape to two glyphs is an error (E20)."""
        shaped = self.shape(text, features)
        assert len(shaped) == 2, (text, features, len(shaped))
        (g1, advance), (g2, _) = shaped
        left, right = self.spans(g1), self.spans(g2)
        smallest = ((advance + right.lo) - left.hi).min()  # inf on a row that either glyph does not occupy
        return None if smallest == np.inf else float(smallest)


@lru_cache(maxsize=2)  # a static's shaper holds its outline rows: keep two, not eighteen
def shaper(weight, italic):
    return Shaper(static_path(weight, italic))


def shape(path, text, features=None, wght=None):
    blob = hb.Blob.from_file_path(str(path))
    face = hb.Face(blob)
    font = hb.Font(face)
    if wght is not None:
        font.set_variations({"wght": wght})
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, features or {})
    return face, buf
