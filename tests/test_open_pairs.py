"""Kerning and spacing open no pair past its word-space limit beyond what is listed, and no accented pair is kerned past its floor (K24).

A real-word pair may open up to half a word space, an artificial pair up to 80 % of one (`tests/open_pairs.py`). Two tests hold that.

The limit itself: every pair of glyphs of the pair texts, with every feature set of `open_pairs.PAIR_SETS`, is measured on the compiled fonts
as HarfBuzz shapes it, at all 18 statics, however it was opened: by kerning, by no kerning or by side bearings. Quotes and the underscore
are left out (K24). `data/limit-baseline.tsv.xz` lists the pairs over their limit with their white (`scripts/write_pair_baselines.py limit`),
for whatever reason: the floor of K3 needs it, the marked-letter rule needs it, or nothing has fitted the pair yet. A pair over its limit that
is not listed, or wider than listed by more than a unit, fails, and so does a listed pair that is within its limit: the list only shrinks,
and a pair is added only with `--accept-new`, which `data/pair-baseline-counts.tsv` counts per static and records.

The kerning past the floor: where the floor needs more than the limit allows, the floor wins and the pair stays. A pair over its limit
whose kerning is more than 6 units above the smallest that clears the floor plus 10 at the master is over-kerned, and the test fails on it,
unless lowering it to that value would close a static between two masters under its floor plus 1.5 (the kerning of those statics is the
interpolation of the two masters, so a pair that a middle weight needs keeps the value that weight needs). It runs at the three masters of
each slant, on the source kerning with the built outlines, and only for pairs where the accents are what opens the pair (the same pair
without them is within the limit). It covers every positive kern, measures a quote or the underscore only beside a glyph that faces 80 % of its height, and leaves a pair alone when lowering
it to its need would break the marked-letter rule of `test_marked_letter_gaps.py` at the master or at a static between two masters, in which case it may keep the smallest kerning that keeps that rule (found by search with the same check), and is over-kerned when
kerned more than 6 units above that (a marked pair with no gap from before the fit is held by the gap of its base pair alone, as that test holds it). A hook sequence
(`test_horn_room.py`) before a text that test measures is held the same way: its need is also what that test asks at the master and at the statics
between (`horn_need`); before any other text it keeps its floor need only.
The pairs that fail it today are listed in `data/overkerned-baseline.tsv.xz` by master, with their kerning (`scripts/write_pair_baselines.py
overkerned`): a pair not listed, or listed and kerned more than a unit more, fails, and so does a listed pair that no longer fails, so the list only shrinks.
When the topmost CHANGELOG heading is a dated release of 1.0.0 or later, the list must be empty.
"""
import math
import unicodedata
from functools import cache
from pathlib import Path

import pytest

from body_gap import TOLERANCE, WEIGHTS, Body, marked_pair_data
from conftest import STATIC_IDS, STATICS, static_path
from open_pairs import (ART_LIMIT, LIMIT_BASELINE, REAL_LIMIT, Font, Kerning, Measure, base_name, baseline_failure,
                        file_counts, is_real_pair, load_listed, read_counts, text_of, OVERKERNED_BASELINE)
from test_horn_room import SEQUENCES as HORN_SEQUENCES, TOLERANCE as HORN_TOLERANCE
from test_ink_floor import font_floor, pair_distance, pair_texts, release_needs_empty_baseline

ROOT = Path(__file__).resolve().parent.parent

WEIGHT = {"Thin": 100, "ExtraLight": 220, "Light": 300, "Regular": 375, "Medium": 450, "SemiBold": 525, "Bold": 650, "ExtraBold": 775, "Black": 900}
# master -> [(neighbouring master, the statics between the two)]
SIDES = {"Thin": [("Regular", ["ExtraLight", "Light"])],
         "Regular": [("Thin", ["ExtraLight", "Light"]), ("Black", ["Medium", "SemiBold", "Bold", "ExtraBold"])],
         "Black": [("Regular", ["Medium", "SemiBold", "Bold", "ExtraBold"])]}
SLACK = 6  # units: a weight between two masters raises both flanking masters by its shortfall, which can overshoot the lower one
MASTER_FILES = {"Thin": ("Thin", False), "Regular": ("Regular", False), "Black": ("Black", False),
                "ThinItalic": ("Thin", True), "RegularItalic": ("Regular", True), "BlackItalic": ("Black", True)}


def smallest_kerning(contours, ids, advance, target):
    """The smallest kerning at or above 0 that puts the pair at least `target` units apart (None past 1024)."""
    from test_ink_floor import pair_distance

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


@pytest.mark.parametrize("master", MASTER_FILES)
def test_no_pair_over_its_word_space_limit_is_kerned_past_what_the_floor_needs(master):
    found = {(x, y): math.ceil(value) for x, y, value, *_ in over_kerned_pairs(master)}
    failure = baseline_failure("overkerned", found, load_listed(OVERKERNED_BASELINE, master), 1)
    assert not failure, failure


def test_the_horn_need_covers_a_second_letter_stored_in_the_other_mark_order():
    """`ṛ̏` is stored decomposed in the text list and composed in the kerning: the horn room still counts toward the need (K24)."""
    path = static_path("Thin", False)
    font, kerning = Font(path), Kerning("Thin")
    a, b = "T_horncomb", "rdotbelow_dblgravecomb"
    t1, t2 = text_of(a, font.rev, kerning.names), text_of(b, font.rev, kerning.names)
    letter = horn_letter(font, a, t1, t2, path)
    assert letter is not None, f"{t1}{t2} is not measured against the horn room"
    floor_need = smallest_kerning(font.contours, (font.order[a], font.order[b]), font.hm[a][0], font_floor(path) + 10)
    need = horn_need(font, path, a, b, letter, kerning.effective(kerning.source.get(letter, letter), kerning.source.get(b, b)))
    assert need > floor_need, f"horn need {need} is not above the floor need {floor_need}"


def test_the_overkerned_baseline_is_counted():
    assert file_counts(OVERKERNED_BASELINE) == read_counts()[1]["overkerned"], "run scripts/write_pair_baselines.py overkerned"


def test_a_release_of_1_0_0_or_later_has_an_empty_overkerned_baseline():
    if release_needs_empty_baseline((ROOT / "CHANGELOG.md").read_text(encoding="utf-8")):
        left = sum(file_counts(OVERKERNED_BASELINE).values())
        assert left == 0, f"{left} pairs over their limit are still kerned past what the floor needs"


@pytest.mark.parametrize("weight,italic", STATICS, ids=STATIC_IDS)
def test_no_pair_is_over_its_word_space_limit_unless_listed(weight, italic):
    measure = Measure(weight, italic)
    static = STATIC_IDS[STATICS.index((weight, italic))]
    assert measure.measured.sum() > 1_000_000, f"only {measure.measured.sum()} pairs measured"
    failure = baseline_failure("limit", measure.over, load_listed(LIMIT_BASELINE, static), 1)
    assert not failure, failure


def test_the_limit_baseline_is_counted():
    assert file_counts(LIMIT_BASELINE) == read_counts()[1]["limit"], "run scripts/write_pair_baselines.py limit"


def test_a_ligature_beside_punctuation_is_a_real_pair_like_its_facing_letter():
    """`f_t` before a dash has the limit of `t` before it, and after a quote that of `f`, not the limit of an artificial pair."""
    assert is_real_pair("t", "\u2014") and is_real_pair("ft", "\u2014") and is_real_pair("fft", "\u2014")
    assert is_real_pair("\u201c", "f") and is_real_pair("\u201c", "ft") and is_real_pair("\u201c", "tt")


def test_a_ligature_is_compared_with_the_plain_letter_that_faces_its_neighbor():
    font = Font(static_path("Regular", False))
    assert base_name(font, "f_t", "ft", last=True) == "t" and base_name(font, "f_t", "ft") == "f"
    assert base_name(font, "f_f_t", "fft", last=True) == "t" and base_name(font, "t_f", "tf", last=True) == "f"
    assert base_name(font, "eacute", "\u00e9", last=True) == "e"
