"""The arithmetic of the kerning fit: what each pair needs, the master values that give it, and the plist entries that hold them.

Nothing here searches or repeats until a value settles, so nothing can stall: `clearance` is a closed form, `solve` looks once at every
whole number a master could take, and `encode` makes one pass over the group blocks. `scripts/fit_kerning.py` runs it on the fonts.

Kerning values are whole numbers; the seeds may be fractions. All distances are in font units (2000 per em).
"""
import hashlib

import numpy as np

# The family that is fitted, set by `family`: nothing in this file names a font. `MASTERS`: the three masters of the weight axis, lightest
# first. `WEIGHT`: the place of each static on that axis, as the sources count it. `BETWEEN`: the weights of the variable font halfway
# between two statics, where only the floor is held. `JUMP`: the change of a limit from one weight to the next that tells a height that
# starts or stops to be shared from the drift of the white. `PAST`: how far a master may close past its own limit to bring a weight between
# two masters under its limit.
MASTERS, WEIGHT, WEIGHTS, MIDDLES, BETWEEN, PLACES, JUMP, PAST = (), {}, (), (), {}, (), None, None
EPS = 1e-6


def family(masters, weight, between, jump, past):
    """Set the family that is fitted. `masters`: three names of `weight`; `weight`: {static: place on the axis}, lightest first; `between`:
    {name: place} of the weights between two statics, lightest first."""
    global MASTERS, WEIGHT, WEIGHTS, MIDDLES, BETWEEN, PLACES, JUMP, PAST
    if len(masters) != 3 or any(m not in weight for m in masters) or sorted(masters, key=weight.get) != list(masters):
        raise ValueError(f"the fit takes three masters on one axis, each at the place of a static, lightest first: {masters} of {weight}")
    MASTERS, WEIGHT, WEIGHTS, BETWEEN = tuple(masters), dict(weight), tuple(weight), dict(between)
    MIDDLES = tuple(w for w in WEIGHTS if w not in MASTERS)
    PLACES = WEIGHTS + tuple(BETWEEN)
    JUMP, PAST = float(jump), float(past)
FEW = 200_000  # corners times heights up to which `reach` takes them all at once


def shares(weight):
    """The shares of (Thin, Regular, Black) in the kerning of a weight."""
    at = {**WEIGHT, **BETWEEN}[weight] if isinstance(weight, str) else weight
    thin, regular, black = (WEIGHT[m] for m in MASTERS)
    if at <= regular:
        t = (at - thin) / (regular - thin)
        return (1 - t, t, 0.0)
    t = (at - regular) / (black - regular)
    return (0.0, 1 - t, t)


# --- what a pair needs -------------------------------------------------------------------------------------------------------------------


class Outlines:
    """The contours of every glyph of one font for `clearance`: each different contour once, as accented letters share theirs."""

    def __init__(self, contours, advance):
        """`contours`: per glyph a list of closed contours (arrays of points); `advance`: per glyph."""
        self.advance = np.asarray(advance, dtype=float)
        self.count = len(contours)
        found, self.shapes, self.keys, which, shift, size = {}, [], [], [], [], []
        for glyph in contours:
            size.append(len(glyph))
            for contour in glyph:
                at = contour[:, 0].min()
                shape = np.round(contour - (at, 0), 6)
                key = shape.tobytes()
                if key not in found:
                    found[key] = len(self.shapes)
                    self.shapes.append(shape)
                    self.keys.append(hashlib.sha256(key).hexdigest()[:32])
                which.append(found[key])
                shift.append(at)
        self.which, self.shift, size = np.array(which), np.array(shift), np.array(size)
        self.inked = np.nonzero(size)[0]
        self.start = (np.cumsum(size) - size)[self.inked]
        self.size = size[self.inked]


def reach(starts, ends, distance, heights):
    """Per height (sorted): how far right an outline grown by `distance` on every side reaches, -inf where it does not reach the height.

    The grown outline is a circle round each corner and each edge moved out by `distance`; its right edge at a height is the farthest of
    those, so this is exact and not sampled. With few heights every corner is set against every height at once, with many each corner
    against the heights it reaches: the same sums either way, so the same numbers."""
    few = len(heights) * len(starts) <= FEW
    out = np.full(len(heights), -np.inf)
    if few:
        dy = heights[None, :] - starts[:, 1:]
        circle = starts[:, :1] + np.sqrt(np.maximum(distance * distance - dy * dy, 0.0))
        near = (heights[None, :] >= starts[:, 1:] - distance) & (heights[None, :] <= starts[:, 1:] + distance)
        out = np.where(near, circle, -np.inf).max(axis=0, initial=-np.inf)
    else:
        low = np.searchsorted(heights, starts[:, 1] - distance, "left")
        high = np.searchsorted(heights, starts[:, 1] + distance, "right")
        for (x, y), i, j in zip(starts, low, high):
            if i < j:
                dy = heights[i:j] - y
                np.maximum(out[i:j], x + np.sqrt(np.maximum(distance * distance - dy * dy, 0.0)), out=out[i:j])
    run = ends - starts
    sloped = np.abs(run[:, 1]) > 1e-6  # the ends of a level edge stand for it
    p, q, run = starts[sloped], ends[sloped], run[sloped]
    normal = np.stack([np.abs(run[:, 1]), -run[:, 0] * np.sign(run[:, 1])], axis=1) / np.hypot(run[:, 0], run[:, 1])[:, None]
    p, q = p + distance * normal, q + distance * normal
    down = p[:, 1] > q[:, 1]
    p[down], q[down] = q[down], p[down].copy()
    slope = (q[:, 0] - p[:, 0]) / (q[:, 1] - p[:, 1])
    if few:
        line = p[:, :1] + slope[:, None] * (heights[None, :] - p[:, 1:])
        inside = (heights[None, :] >= p[:, 1:]) & (heights[None, :] <= q[:, 1:])
        return np.maximum(out, np.where(inside, line, -np.inf).max(axis=0, initial=-np.inf))
    low, high = np.searchsorted(heights, p[:, 1], "left"), np.searchsorted(heights, q[:, 1], "right")
    for (x, y), s, i, j in zip(p, slope, low, high):
        if i < j:
            np.maximum(out[i:j], x + s * (heights[i:j] - y), out=out[i:j])
    return out


def contour_gaps(outlines, distance, known=None):
    """Per pair of the different contours of `outlines`, both starting at x = 0: how far the second must start after the first to stand
    `distance` from it, -inf where the two never come nearer. `clearance` builds the glyphs from it.

    `known`: (the `keys` of the contours, the matrix) of an earlier answer for the same distance. A pair of two contours found there is
    taken from it, so after a drawn change only the contours that are new are measured, against every other one. The numbers are the same
    either way: each is the largest of terms that depend on the two contours alone."""
    o = outlines
    points = np.concatenate(o.shapes)
    size = np.array([len(s) for s in o.shapes])
    start = np.cumsum(size) - size
    between = np.full((len(size), len(size)), -np.inf)
    new = np.ones(len(size), dtype=bool)
    if known is not None:
        at = {str(k): i for i, k in enumerate(known[0])}
        old = np.array([at.get(k, -1) for k in o.keys])
        new = old < 0
        between[np.ix_(~new, ~new)] = np.asarray(known[1])[np.ix_(old[~new], old[~new])]
        if not new.any():
            return between
    heights, row = np.unique(points[:, 1], return_inverse=True)
    x = points[:, 0]
    fresh = np.repeat(new, size)  # the corners of the new contours, for the contours that are known
    few, few_row = np.unique(points[fresh, 1], return_inverse=True)
    few_x, few_start = x[fresh], np.cumsum(size[new]) - size[new]
    mirror = np.array([-1.0, 1.0])
    for i, shape in enumerate(o.shapes):
        after = np.roll(shape, -1, axis=0)
        if new[i]:
            right = reach(shape, after, distance, heights)
            between[i] = np.maximum(between[i], np.maximum.reduceat(right[row] - x, start))
            left = reach(shape * mirror, after * mirror, distance, heights)  # how far left the grown contour reaches, as a positive number
            between[:, i] = np.maximum(between[:, i], np.maximum.reduceat(left[row] + x, start))
        else:
            right = reach(shape, after, distance, few)
            between[i, new] = np.maximum(between[i, new], np.maximum.reduceat(right[few_row] - few_x, few_start))
            left = reach(shape * mirror, after * mirror, distance, few)
            between[new, i] = np.maximum(between[new, i], np.maximum.reduceat(left[few_row] + few_x, few_start))
    return between


def clearance(outlines, distance, gaps=None):
    """Matrix of the smallest kerning from which on a pair is at least `distance` apart, -inf where the pair never comes nearer.

    "From which on" is the right end of every kerning that is too close: with more kerning the pair stays clear. A smaller kerning may be
    clear too, with one glyph past the other, and is never meant. Two outlines are nearest at a corner of one of them, so it is enough to
    set the corners of the second glyph against the grown first glyph, and the corners of the first against the grown second.
    `gaps`: `contour_gaps` of the same outlines and distance, where the caller keeps them."""
    o = outlines
    between = contour_gaps(o, distance) if gaps is None else gaps
    need = np.full((o.count, o.count), -np.inf)
    for glyph, at, n in zip(o.inked, o.start, o.size):
        part = slice(at, at + n)
        line = (between[o.which[part]] + o.shift[part, None]).max(axis=0)
        need[glyph, o.inked] = np.maximum.reduceat(line[o.which] - o.shift, o.start)
    return need - o.advance[:, None]


def clear_of_marks(first, advance, marks, distance):
    """The smallest kerning from which on a glyph is at least `distance` from the marks typed after its neighbor, -inf where it never
    comes nearer. `first`: the contours of the glyph, `advance`: its advance; `marks`: the contours of the marks, placed where they stand
    from the origin of the neighbor. The kerning of the pair moves them with the neighbor, and `clearance` of the pair alone does not
    see them: a grave typed after a small letter stands under the arm of a `T` that the letter itself is clear of."""
    return float(clearance(Outlines([list(first), list(marks)], [advance, 0.0]), distance)[0, 1])


def whites(high, low, advance):
    """Matrix of the narrowest white between two glyphs with no kerning, inf where they share no height. `high`, `low`: per glyph the
    rightmost and leftmost ink on each row (-inf and inf on a row without ink)."""
    out = np.empty((len(high), len(low)), dtype=np.float32)
    high, low = np.asarray(high, dtype=np.float32), np.asarray(low, dtype=np.float32)
    for g in range(len(high)):
        rows = np.nonzero(np.isfinite(high[g]))[0]
        out[g] = (low[:, rows] - high[g, rows]).min(axis=1) if len(rows) else np.inf
    return out + np.asarray(advance, dtype=np.float32)[:, None]


def mouths(high, low, advance):
    """Matrix of the smallest kerning at which neither glyph stands inside the mouth of the other, -inf where there is none. A glyph has a
    mouth at the heights of its neighbor where its ink reaches farther both above and below them, as `C` has beside a dash; the neighbor is
    out of it up to the shorter of the two lips. `high`, `low`: as in `whites`."""
    high, low, advance = np.asarray(high, dtype=float), np.asarray(low, dtype=float), np.asarray(advance, dtype=float)
    count, rows = high.shape
    inked = np.isfinite(high)
    has = inked.any(axis=1)
    bottom, top = inked.argmax(axis=1), rows - 1 - inked[:, ::-1].argmax(axis=1)

    def lips(edge):  # (glyph, neighbor): how far right the ink of the glyph reaches both above and below the neighbor
        none = np.full((count, 1), -np.inf)
        under = np.concatenate([none, np.maximum.accumulate(edge, axis=1)], axis=1)  # [r]: the rows below r
        over = np.concatenate([np.maximum.accumulate(edge[:, ::-1], axis=1)[:, ::-1], none], axis=1)  # [r]: row r and the rows above
        return np.minimum(under[:, bottom], over[:, top + 1])

    first = lips(high) - low.min(axis=1)[None, :]  # the second glyph is clear of the first
    second = high.max(axis=1)[:, None] + lips(-low).T  # the first is clear of the second
    out = np.maximum(first, second) - advance[:, None]
    out[~has, :] = out[:, ~has] = -np.inf
    return out


# --- the master values --------------------------------------------------------------------------------------------------------------------


def limits_at_the_lips(limit, allowed, mouth):
    """The limits with the white inside a mouth left out: where one glyph faces the mouth of the other, the space between the two ends at the
    lips. `allowed`: the white a limit permits; `mouth`: as from `mouths`. A pair without a limit gets none."""
    return np.where(np.isfinite(limit), np.maximum(limit, allowed + mouth), np.inf)


def at_jumps(limit):
    """The limits (pairs, 9) under which a jump of the limit pulls no master: at each master the largest limit of the next weights where it is
    `JUMP` or more above the master's own, `-inf` where it is not.

    The white is measured over the heights two glyphs share. At Thin Italic the quote of `h’` ends just above the arch, so its white runs to the
    ascender and reads 929 units, against 460 at ExtraLight. Without this stop that one weight pulls the quote 341 units into the h."""
    limit = np.asarray(limit, dtype=float)
    held = np.full(limit.shape, -np.inf)
    for m in (WEIGHTS.index(x) for x in MASTERS):
        for n in (m - 1, m + 1):
            if 0 <= n < len(WEIGHTS):
                jumps = np.isfinite(limit[:, m]) & (limit[:, n] >= limit[:, m] + JUMP)
                held[jumps, m] = np.maximum(held[jumps, m], limit[jumps, n])
    return held


def statics_of(values, places=None):
    """(pairs, 3) master values -> (pairs, statics) values at the statics, or at `places`."""
    return np.asarray(values, dtype=float) @ np.array([shares(w) for w in places or WEIGHTS]).T


def past_limits(limit):
    """The values (pairs, 9) that no weight may close past for the sake of another: `PAST` under its own limit, or under zero where the limit
    is wider or there is none. Never counted from where the pair stands: each further fit would then close it by `PAST` again."""
    return np.minimum(np.asarray(limit, dtype=float), 0) - PAST


def solve(seed, floor, aim, limit, least=None, stop=None, rounding=0.5, batch=1_000_000):
    """The master values of each pair, whole numbers where they change.

    `seed` (pairs, 3): the values to start from. The rest is per pair and weight (pairs, 9 or all of `PLACES`), as kerning: `floor` the smallest that keeps the
    pair off its neighbor, `aim` the one a fitted pair gets, `limit` the largest the word space allows, `least` a hard lower bound of its
    own (the body gap of the base pair), `stop` the value under which no limit pulls the pair, though it may stand there already.

    A pair that holds everything at its seed keeps it. Any other takes, of all whole-number triples that hold the lower bounds, the one with
    the least kerning past its limits, summed over the weights, and of those the one nearest its seed. The lower bound is the aim at a
    weight where the seed is under the floor, and the smaller of seed and aim where it is not, so a pair over its limit is lowered to its aim
    or its stop, whichever comes first, and no further. No master opens farther than it would have to if it alone held the lower bounds, so none
    opens to let another close, and a pair that holds its lower bounds opens at no master. For a given Regular value the best Thin and Black values follow at once, so every
    Regular value that can matter is tried once: the number of steps is known before the first one.
    """
    seed = np.asarray(seed, dtype=float)
    n = len(seed)
    places = PLACES[: np.shape(floor)[1]]
    share = np.array([shares(w) for w in places])
    master = np.array([w in MASTERS for w in places])
    value = seed @ share.T
    whole = np.abs(seed - np.round(seed)).max(axis=1, initial=0) < EPS
    margin = np.where(master & whole[:, None], 0.0, rounding)  # the compiled kerning is rounded where the value is not whole
    least = np.full((n, len(places)), -np.inf) if least is None else np.asarray(least, dtype=float)
    short = value - margin < np.asarray(floor) - EPS
    upper = np.asarray(limit, dtype=float) - np.where(master, 0.0, rounding)
    # A weight at which the two glyphs never come near has no aim of its own: it takes the lowest of the other weights, or, with none, is
    # only lowered to its limit. So every lower bound is finite.
    aim = np.asarray(aim, dtype=float)
    lowest = np.where(np.isfinite(aim), aim, np.inf).min(axis=1, keepdims=True)
    lowest = np.where(np.isfinite(lowest), lowest, np.minimum(value, upper).min(axis=1, keepdims=True))
    aim = np.where(np.isfinite(aim), aim, lowest)
    held = aim if stop is None else np.maximum(aim, stop)
    lower = np.maximum(np.where(short, aim, np.minimum(value, held)), least)
    moved = short.any(axis=1) | (value < least - EPS).any(axis=1) | (value > np.asarray(limit) - margin + EPS).any(axis=1)
    out = seed.copy()
    todo = np.nonzero(moved)[0]
    if not len(todo):
        return out, moved
    s, lo, up = seed[todo], lower[todo], upper[todo]
    thin, regular, black = (WEIGHTS.index(m) for m in MASTERS)
    light = [i for i in range(len(places)) if not master[i] and share[i, 0] > 0]
    heavy = [i for i in range(len(places)) if not master[i] and share[i, 2] > 0]
    start = np.round(s)
    # how far each master may open: what it takes with the other two at their seeds, or at their own lower bounds where those are higher
    ends = np.maximum(np.ceil(s - EPS), np.ceil(lo[:, [thin, regular, black]] - EPS))
    roof = ends.copy()
    for m in range(3):
        others = [k for k in range(3) if k != m]
        for i in np.nonzero(share[:, m] > 0)[0]:
            roof[:, m] = np.maximum(roof[:, m], np.ceil((lo[:, i] - ends[:, others] @ share[i, others]) / share[i, m] - EPS))
    least_end = np.ceil(lo - EPS)
    drop, rise = least_end[:, regular], roof[:, 1]  # the Regular values that can matter
    tries = (rise - drop).astype(int) + 1
    order = np.argsort(tries, kind="stable")
    at = 0
    while at < len(order):
        width = tries[order[at]]
        end = at + 1
        # pairs of about the same number of tries together, in blocks of at most `batch` cells
        while end < len(order) and tries[order[end]] <= max(width * 1.5, width + 8) and (end - at + 1) * tries[order[end]] <= batch:
            end += 1
        part = order[at:end]
        width = int(tries[part].max())
        r = drop[part][:, None] + np.arange(width)[None, :]
        beyond = r > rise[part][:, None]
        ends = []
        for group, end_index, side in ((light, 0, thin), (heavy, 2, black)):
            low = np.repeat(lo[part, side][:, None], width, axis=1)
            high = np.repeat(up[part, side][:, None], width, axis=1)
            for i in group:
                low = np.maximum(low, (lo[part, i][:, None] - share[i, 1] * r) / share[i, end_index])
                high = np.minimum(high, (up[part, i][:, None] - share[i, 1] * r) / share[i, end_index])
            low, high = np.ceil(low - EPS), np.floor(high + EPS)
            ends.append(np.maximum(np.minimum(start[part, end_index][:, None], high), low))
        t, b = ends
        beyond |= (t > roof[part, 0][:, None]) | (b > roof[part, 2][:, None])
        over = np.zeros(r.shape)
        for i in range(len(places)):
            over += np.maximum(share[i, 0] * t + share[i, 1] * r + share[i, 2] * b - up[part, i][:, None], 0.0)
        change = np.abs(t - s[part, 0][:, None]) + np.abs(r - s[part, 1][:, None]) + np.abs(b - s[part, 2][:, None])
        over[beyond], change[beyond] = np.inf, np.inf
        over = np.round(over, 3)
        best = over.min(axis=1)
        change = np.where(over <= best[:, None], change, np.inf)
        pick = change.argmin(axis=1)  # the lowest Regular value where several are as near
        rows = np.arange(len(part))
        out[todo[part]] = np.stack([t[rows, pick], r[rows, pick], b[rows, pick]], axis=1)
        at = end
    assert np.isfinite(out).all(), "a pair without a finite value"
    return out, moved


# --- the plist entries ------------------------------------------------------------------------------------------------------------------


def effective(kerning, groups, names):
    """Matrix of the kerning of every pair of `names`, resolved as the compiler does: glyph and glyph, glyph and group, group and glyph,
    group and group."""
    index = {n: i for i, n in enumerate(names)}
    members = {g: np.array([index[m] for m in ms if m in index], dtype=int) for g, ms in groups.items()}
    out = np.zeros((len(names), len(names)))
    for rank in ((True, True), (True, False), (False, True), (False, False)):  # weakest first
        for first, row in kerning.items():
            if first.startswith("public.kern1.") != rank[0]:
                continue
            a = members.get(first) if rank[0] else ([index[first]] if first in index else None)
            if a is None or not len(a):
                continue
            for second, value in row.items():
                if second.startswith("public.kern2.") != rank[1]:
                    continue
                b = members.get(second) if rank[1] else ([index[second]] if second in index else None)
                if b is not None and len(b):
                    out[np.ix_(a, b)] = value
    return out


def _most(values):
    """The most frequent value, the smallest of several."""
    found, count = np.unique(values, return_counts=True)
    return found[count.argmax()]


def _block(cells, rows_first):
    """The fewest entries found for one block of value numbers (first group x second group): (group value, {row: value}, {column: value},
    exceptions as a mask). An exception beats a row, a row beats a column, a column beats the group. A font holds every glyph pair of a row
    or a column entry by itself, so a line that still has the group value anywhere gets none."""
    base = _most(cells)
    held = np.full(cells.shape, base)
    rows, columns = {}, {}
    for axis in ((0, 1) if rows_first else (1, 0)):
        for i in range(cells.shape[axis]):
            line = cells[i] if axis == 0 else cells[:, i]
            if (line == base).any():
                continue
            now = held[i] if axis == 0 else held[:, i]
            free = np.array([axis == 0 or r not in rows for r in range(len(line))])  # a row entry beats the column
            if not free.any():
                continue
            best = _most(line[free])
            if ((line != now) & free).sum() - ((line != best) & free).sum() > 1:
                if axis == 0:
                    rows[i] = best
                    held[i] = best
                else:
                    columns[i] = best
                    held[free, i] = best
    return base, rows, columns, cells != held


def glyph_pairs(kerning, groups, names):
    """How many glyph pairs a font compiled from a kerning dictionary holds one by one, at 4 bytes each: all but those of two groups."""
    index = {n: i for i, n in enumerate(names)}
    held = np.zeros((len(names), len(names)), dtype=bool)
    for first, row in kerning.items():
        for second in row:
            if not (first.startswith("public.kern1.") and second.startswith("public.kern2.")):
                a, b = ([index[m] for m in groups.get(key, [key]) if m in index] for key in (first, second))
                held[np.ix_(a, b)] = True
    return int(held.sum())


def encode(values, groups, names):
    """Kerning dictionaries, one per master, that give every pair of `names` its value in `values` (masters, first, second). Every master
    gets the same keys. The fonts hold as few pairs of single glyphs as the groups allow (`glyph_pairs`), then the files as few entries."""
    index = {n: i for i, n in enumerate(names)}
    count = len(names)
    flat = values.reshape(len(values), -1).T
    triples, number = np.unique(flat, axis=0, return_inverse=True)
    number = number.reshape(count, count)
    sides = []
    for prefix in ("public.kern1.", "public.kern2."):
        grouped = {g: sorted(index[m] for m in ms if m in index) for g, ms in sorted(groups.items()) if g.startswith(prefix)}
        seen = {m for ms in grouped.values() for m in ms}
        assert sum(map(len, grouped.values())) == len(seen), f"a glyph in two {prefix} groups"
        sides.append([(g, ms) for g, ms in grouped.items() if ms] + [(None, [i]) for i in range(count) if i not in seen])
    zero = np.nonzero((triples == 0).all(axis=1))[0]
    zero = int(zero[0]) if len(zero) else -1
    entries = {}
    for first, a in sides[0]:
        for second, b in sides[1]:
            cells = number[np.ix_(a, b)]
            if (cells == zero).all():
                continue
            if first is None and second is None:
                entries[(names[a[0]], names[b[0]])] = cells[0, 0]
                continue
            if first is None or second is None:  # one line: its group entry is the glyph-and-group one
                base = zero if (cells == zero).any() else _most(cells)
                rows, columns, extra = {}, {}, cells != base
            else:
                options = [_block(cells, rows_first) for rows_first in (True, False)]
                base, rows, columns, extra = min(options, key=lambda o: len(o[1]) + len(o[2]) + int(o[3].sum()))
            if base != zero:
                entries[(first or names[a[0]], second or names[b[0]])] = base
            for i, v in rows.items():
                entries[(names[a[i]], second)] = v
            for j, v in columns.items():
                entries[(first, names[b[j]])] = v
            for i, j in zip(*np.nonzero(extra)):
                entries[(names[a[i]], names[b[j]])] = cells[i, j]
    out = []
    for m in range(len(values)):
        kerning = {}
        for (first, second), v in sorted(entries.items()):
            value = float(triples[v, m])
            kerning.setdefault(first, {})[second] = int(value) if value == int(value) else value
        out.append(kerning)
    return out
