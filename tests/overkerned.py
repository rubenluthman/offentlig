"""Pairs over their word-space limit that are kerned past what the floor needs (K24), by master.

`test_open_pairs.py` states the rule and holds it; `scripts/write_pair_baselines.py overkerned` writes the list.
"""
import math
import unicodedata
from functools import cache

from body_gap import TOLERANCE, WEIGHTS, Body, marked_pair_data
from conftest import MASTER_FILES, SIDES, WEIGHT, static_path
from floor import font_floor, pair_distance, pair_texts
from horn_lists import SEQUENCES as HORN_SEQUENCES, TOLERANCE as HORN_TOLERANCE
from open_pairs import ART_LIMIT, REAL_LIMIT, Font, Kerning, base_name, is_real_pair, text_of

SLACK = 6  # units: a weight between two masters raises both flanking masters by its shortfall, which can overshoot the lower one


def smallest_kerning(contours, ids, advance, target):
    """The smallest kerning at or above 0 that puts the pair at least `target` units apart (None past 1024)."""
    def clears(k):
        return pair_distance(contours, ids[0], ids[1], advance + k, cap=target + 1) >= target

    if clears(0):
        return 0
    hi = 1
    while not clears(hi):
        hi *= 2
        if hi > 1024:
            return None
    lo = hi // 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        hi, lo = (mid, lo) if clears(mid) else (hi, mid)
    while not all(clears(hi + j) for j in range(1, 4)):
        hi += 1
    return hi


@cache
def measured_texts(path):
    """The texts `test_horn_room.py` measures a hook sequence against, each in its composed and its decomposed form: a pair's second
    letter reaches the kerning as one form and the text list holds the other (`ṛ̏`), and a pair left out here loses its horn need."""
    texts = pair_texts(path)
    return frozenset(texts) | {unicodedata.normalize(form, text) for text in texts for form in ("NFC", "NFD")}


def horn_letter(font, a, t1, t2, path):
    """The letter a hook sequence stands on, or None where `a` is no such sequence or `t2` is no text the horn test measures it against."""
    if t1 not in HORN_SEQUENCES or t2 not in measured_texts(path):
        return None
    letter = base_name(font, a, t1, last=True)
    return letter if letter in font.order else None


def horn_need(font, path, a, b, letter, plain):
    """The smallest kerning at or above 0 that keeps a hook sequence (`K T k t`, `S s` with the macron) as clear of the next text as
    `test_horn_room.py` asks: twice the floor, or what the letter keeps without its hook (kerned by `plain`) where that is less, less its tolerance."""
    clear = 2 * font_floor(path)
    had = pair_distance(font.contours, font.order[letter], font.order[b], font.hm[letter][0] + plain, cap=clear + 1)
    target = min(clear, had) - HORN_TOLERANCE
    if target <= 0:
        return 0
    need = smallest_kerning(font.contours, (font.order[a], font.order[b]), font.hm[a][0], target)
    return 0 if need is None else need


def held_by_a_middle_weight(middles, x, y, a, b, lowered, kerning=None, horn=None, t2=None):
    """True when a static between two masters needs more kerning than the interpolation gives with this master at `lowered`."""
    for neighbour, font, path, mine, theirs in middles:
        if a not in font.order or b not in font.order:
            continue
        needed = smallest_kerning(font.contours, (font.order[a], font.order[b]), font.hm[a][0], font_floor(path) + 1.5)
        if horn is not None and horn in font.order and t2 in measured_texts(path):
            sx, sy = kerning.source.get(horn, horn), kerning.source.get(b, b)
            plain = mine * kerning.effective(sx, sy) + theirs * neighbour.effective(sx, sy)
            needed = max(needed or 0, horn_need(font, path, a, b, horn, plain))
        if needed is not None and mine * lowered + theirs * neighbour.effective(x, y) < needed + 1:
            return True
    return False


def held_by_the_marked_letter_rule(bodies, data, italic, master_weight, pair, kerning, statics, need):
    """True when lowering a pair the marked-letter rule covers to `need` would close its body gap under the rule at this master or at a static
    between two masters (`test_marked_letter_gaps.py`): the smaller of its gap before the fit and the gap of its base pair, less the tolerance.
    The rule wins over the limit, as the floor does (K24). `statics` lists (weight, share of this master, share of the neighbour, neighbour kerning)."""
    (x, y), (a, b) = pair
    before = data.get((italic, a, b))
    body = bodies[master_weight]
    if before is None and not (body.marked(a) or body.marked(b)):
        return False
    base_a, base_b = body.base(a), body.base(b)
    bx, by = kerning.source.get(base_a, base_a), kerning.source.get(base_b, base_b)
    for weight, mine, theirs, neighbour in [(master_weight, 1.0, 0.0, None)] + statics:
        other = (lambda p, q: neighbour.effective(p, q)) if neighbour else (lambda p, q: 0)
        kern = mine * need + theirs * other(x, y)
        base_kern = mine * kerning.effective(bx, by) + theirs * other(bx, by)
        base_gap = bodies[weight].gap(base_a, base_b, base_kern) if base_a and base_b else None
        if before is None and base_gap is None:
            return False  # not a pair the rule covers
        allowed = min(g for g in (None if before is None else before[WEIGHTS.index(weight)], base_gap) if g is not None) - TOLERANCE
        if bodies[weight].gap(a, b, kern) < allowed:
            return True
    return False


MINIMUM = 1  # every positive kern: a pair kerned 1 to 49 units past its need counts too


def over_kerned_pairs(master, minimum=MINIMUM):
    """(first, second, value, need, share of a word space, text) of each pair over its limit and kerned past the floor, at one master."""
    weight, italic = MASTER_FILES[master]
    path = static_path(weight, italic)
    font = Font(path)
    kerning = Kerning(master)
    aim = font_floor(path) + 10
    style = "Italic" if italic else ""
    root = master.replace("Italic", "")
    data = marked_pair_data()
    bodies = {weight: Body(path)}
    statics = []   # (weight, share of this master, share of the neighbour, neighbour kerning) of each static between two masters
    middles = []   # (neighbouring master's kerning, middle static font, its path, weight of this master, weight of the neighbour)
    for other, weights in SIDES[root]:
        neighbour = Kerning(other + style)
        for w in weights:
            toward_other = (WEIGHT[w] - WEIGHT[root]) / (WEIGHT[other] - WEIGHT[root])
            middles.append((neighbour, Font(static_path(w, italic)), static_path(w, italic), 1 - toward_other, toward_other))
            bodies[w] = Body(static_path(w, italic))
            statics.append((w, 1 - toward_other, toward_other, neighbour))
    plain_cache = {}
    found = []
    for x, y, value in kerning.pairs_from(minimum):
        a, b = kerning.names.get(x, x), kerning.names.get(y, y)
        if a not in font.order or b not in font.order or not font.measurable(a, b):
            continue
        t1, t2 = text_of(a, font.rev, kerning.names), text_of(b, font.rev, kerning.names)
        if t1 is None or t2 is None:
            continue
        white = font.narrowest(a, b, font.hm[a][0] + value)
        if white is None:
            continue
        limit = REAL_LIMIT if is_real_pair(t1, t2) else ART_LIMIT
        if white / font.word <= limit:
            continue
        p1, p2 = base_name(font, a, t1, last=True), base_name(font, b, t2)
        if p1 is not None and p2 is not None:
            if (p1, p2) not in plain_cache:
                plain = kerning.effective(kerning.source.get(p1, p1), kerning.source.get(p2, p2))
                w = font.narrowest(p1, p2, font.hm[p1][0] + plain)
                plain_cache[(p1, p2)] = None if w is None else w / font.word
            if plain_cache[(p1, p2)] is not None and plain_cache[(p1, p2)] > limit:
                continue
        need = smallest_kerning(font.contours, (font.order[a], font.order[b]), font.hm[a][0], aim)
        letter = horn_letter(font, a, t1, t2, path)
        if need is not None and letter is not None:
            need = max(need, horn_need(font, path, a, b, letter, kerning.effective(kerning.source.get(letter, letter), kerning.source.get(b, b))))
        if need is None or need + SLACK >= value or held_by_a_middle_weight(middles, x, y, a, b, need, kerning, letter, t2):
            continue
        marked = lambda k: held_by_the_marked_letter_rule(bodies, data, italic, weight, ((x, y), (a, b)), kerning, statics, k)
        if marked(need):   # the marked-letter rule needs more: the pair may keep what the rule needs, and no more than SLACK above it
            if marked(value):
                continue   # the pair is already under the rule at its own kerning: nothing to lower it to
            lo, hi = need, math.ceil(value)
            while hi - lo > 1:
                mid = (lo + hi) // 2
                lo, hi = (mid, hi) if marked(mid) else (lo, mid)
            need = hi
            if need + SLACK >= value:
                continue
        found.append((x, y, value, need, white / font.word, t1 + t2))
    return found
