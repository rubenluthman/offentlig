"""Contours of a built glyph: their bounds, their polygons and the runs of ink along a line."""
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen


def polygons(font, name):
    gs = font.getGlyphSet()
    pen = DecomposingRecordingPen(gs)
    gs[name].draw(pen)
    out, cur, last = [], [], None
    for op, args in pen.value:
        if op == "moveTo":
            cur, last = [args[0]], args[0]
        elif op == "lineTo":
            cur.append(args[0]); last = args[0]
        elif op == "qCurveTo":
            offs, end, p0 = list(args[:-1]), args[-1], last
            for i, c in enumerate(offs):
                nxt = end if i == len(offs) - 1 else ((c[0] + offs[i + 1][0]) / 2, (c[1] + offs[i + 1][1]) / 2)
                for j in range(1, 9):
                    t = j / 8
                    cur.append(((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * nxt[0],
                                (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * nxt[1]))
                p0 = nxt
            last = end
        elif op in ("closePath", "endPath") and cur:
            out.append(cur); cur = []
    return out


def runs(polys, coord, horizontal):
    hits = []
    for poly in polys:
        for i, a in enumerate(poly):
            b = poly[(i + 1) % len(poly)]
            (ax, ay), (bx, by) = (a, b) if horizontal else ((a[1], a[0]), (b[1], b[0]))
            if (ay <= coord < by) or (by <= coord < ay):
                hits.append((ax + (coord - ay) / (by - ay) * (bx - ax), 1 if by > ay else -1))
    hits.sort()
    res, wind, start = [], 0, None
    for x, d in hits:
        prev, wind = wind, wind + d
        if prev == 0 and wind != 0:
            start = x
        elif prev != 0 and wind == 0:
            res.append((start, x))
    return res


def run_at(runs_, y):
    inside = [r for r in runs_ if r[0] <= y <= r[1]]
    return inside[0] if inside else min(runs_, key=lambda r: abs((r[0] + r[1]) / 2 - y))


def thickness(font, ch, y_centre, column):
    """Bar thickness of `ch`: the vertical run through `y_centre` at the x that `column(polys)` picks."""
    cmap = font.getBestCmap()
    polys = polygons(font, cmap[ord(ch)])
    r = run_at(runs(polys, column(polys), False), y_centre)
    return r[1] - r[0]


def left_end(y):
    return lambda polys: runs(polys, y, True)[0][0] + 40


def h_stem(font):
    polys = polygons(font, font.getBestCmap()[ord("H")])
    cap = font["OS/2"].sCapHeight
    r = runs(polys, cap * 0.25, True)[0]
    return r[1] - r[0]


def contour_bounds(font, glyph_name):
    """Bounds (xMin, yMin, xMax, yMax) of every contour of the decomposed glyph."""
    gs = font.getGlyphSet()
    rec = DecomposingRecordingPen(gs)
    gs[glyph_name].draw(rec)
    out, current = [], []
    for op, args in rec.value:
        current.append((op, args))
        if op in ("closePath", "endPath"):
            pen = BoundsPen(gs)
            for o, a in current:
                getattr(pen, o)(*a)
            out.append(pen.bounds)
            current = []
    return out
