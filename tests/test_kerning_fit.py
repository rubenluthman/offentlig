"""The arithmetic of the kerning fit (`scripts/kerning_fit.py`), on small outlines and bounds: no built font is read.

Each test holds one way an earlier fit went wrong: a search that never ended on a fractional value, a kerning on the far side of a crossing,
a middle weight's shortfall added in full to both masters, a limit that undid the floor, and entries lost between the solution and the plist.
"""
import itertools
import sys

import numpy as np
import pytest

from conftest import ROOT, SOURCES
from typeface_production.checks.ink import fast_distance

sys.path.insert(0, str(ROOT / "scripts"))
import kerning_fit as fit  # noqa: E402
import fit_kerning  # noqa: E402

fit_kerning.family()  # the masters, the statics and the numbers of the family in this repository

NUMBERS = SOURCES / "kerning.toml"  # the numbers of the family in this repository
NINE = len(fit.WEIGHTS)
MASTER = [fit.WEIGHTS.index(m) for m in fit.MASTERS]
INF = np.inf


def box(x0, y0, x1, y1):
    return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], dtype=float)


def blob(rng, points=9):
    """A closed outline of random corners round a center."""
    angle = np.sort(rng.uniform(0, 2 * np.pi, points))
    radius = rng.uniform(40, 260, points)
    return np.stack([300 + radius * np.cos(angle), rng.uniform(0, 400) + radius * np.sin(angle)], axis=1)


def distance(first, second, offset):
    first, second = ([np.concatenate([c, c[:1]]) for c in glyph] for glyph in (first, second))  # the tests' contours end where they start
    return fast_distance(first, [c + (offset, 0) for c in second], 2000.0)


def bounds(value, shape=NINE):
    return np.full((1, shape), float(value))


# --- clearance


def test_the_clearance_is_the_kerning_at_which_the_outlines_are_that_far_apart():
    rng = np.random.default_rng(7)
    glyphs = [[blob(rng)] + ([blob(rng, 5)] if i % 3 == 0 else []) for i in range(14)]
    advance = rng.uniform(300, 700, len(glyphs))
    need = fit.clearance(fit.Outlines(glyphs, advance), 40.0)
    checked = 0
    for a, b in itertools.product(range(len(glyphs)), repeat=2):
        if not np.isfinite(need[a, b]):
            assert min(distance(glyphs[a], glyphs[b], x) for x in range(-1200, 1200, 20)) >= 40 - 1e-6
            continue
        checked += 1
        assert distance(glyphs[a], glyphs[b], advance[a] + need[a, b]) == pytest.approx(40, abs=1e-4), (a, b)
        for more in (1, 15, 80, 400):  # it stays clear from there on
            assert distance(glyphs[a], glyphs[b], advance[a] + need[a, b] + more) >= 40 - 1e-4, (a, b, more)
    assert checked > 150


def test_after_a_drawn_change_only_the_new_contours_are_measured_and_the_clearance_is_the_same(monkeypatch):
    rng = np.random.default_rng(11)
    glyphs = [[blob(rng)] + ([blob(rng, 5)] if i % 3 == 0 else []) for i in range(14)]
    advance = rng.uniform(300, 700, len(glyphs))
    before = fit.Outlines(glyphs, advance)
    known = before.keys, fit.contour_gaps(before, 40.0)
    drawn = [list(g) for g in glyphs]
    drawn[3] = [blob(rng), blob(rng, 6)]  # one glyph redrawn, one with a contour more, one that takes a contour of another
    drawn[8] = drawn[8] + [blob(rng, 4)]
    drawn[5] = [glyphs[2][0] + (35.0, 0.0)]
    after = fit.Outlines(drawn, advance)
    measured = []
    reach = fit.reach
    monkeypatch.setattr(fit, "reach", lambda starts, ends, distance, heights: measured.append(len(heights)) or reach(starts, ends, distance, heights))
    full = fit.contour_gaps(after, 40.0)
    all_heights, calls = max(measured), len(measured)
    del measured[:]
    gaps = fit.contour_gaps(after, 40.0, known)
    partial = sorted(measured)
    assert np.array_equal(gaps, full)  # to the last bit: the incremental fit rests on it
    assert np.array_equal(fit.clearance(after, 40.0, gaps), fit.clearance(after, 40.0))
    new = [k not in set(known[0]) for k in after.keys]
    assert sum(new) == 3 and len(partial) == calls
    assert partial[-2 * sum(new):] == [all_heights] * (2 * sum(new))  # the new contours against all heights,
    assert max(partial[: -2 * sum(new)]) < all_heights / 2  # the known ones against the heights of the new corners only
    monkeypatch.setattr(fit, "reach", None)
    assert np.array_equal(fit.contour_gaps(after, 40.0, (after.keys, full)), full)  # nothing new: nothing measured
    monkeypatch.undo()
    assert not np.array_equal(fit.contour_gaps(after, 40.0), fit.contour_gaps(after, 41.0))


@pytest.mark.parametrize("few", [0, 10**9])
def test_the_reach_is_the_same_with_every_height_at_once_and_one_corner_at_a_time(monkeypatch, few):
    rng = np.random.default_rng(5)
    shape = np.round(blob(rng, 40))
    shape[7, 1] = shape[6, 1]  # a level edge
    heights = np.unique(np.concatenate([shape[:, 1], shape[:, 1] + 25.0, rng.uniform(-400, 800, 300)]))
    usual = fit.reach(shape, np.roll(shape, -1, axis=0), 25.0, heights)
    monkeypatch.setattr(fit, "FEW", few)
    assert np.array_equal(fit.reach(shape, np.roll(shape, -1, axis=0), 25.0, heights), usual)
    assert np.isfinite(usual).any() and not np.isfinite(usual).all()


def test_the_clearance_is_past_a_crossing():
    """A dot under an arm is clear inside the arm's reach too; the kerning of the pair is the one with the glyphs side by side."""
    arm = [box(0, 600, 500, 700), box(0, 0, 100, 700)]
    dot = [box(0, 0, 60, 60)]
    tall = [box(0, 0, 60, 800)]
    need = fit.clearance(fit.Outlines([arm, dot, tall], [500, 60, 60]), 30.0)
    assert need[0, 1] == pytest.approx(100 + 30 - 500)  # beside the stem, under the arm
    assert need[0, 2] == pytest.approx(30)  # not -370, where the tall glyph would stand in the arm
    assert distance(arm, tall, 500 - 560 - 30) >= 30  # clear too, on the far side: never meant


def test_a_pair_that_shares_no_height_and_never_comes_near_has_no_clearance():
    need = fit.clearance(fit.Outlines([[box(0, 0, 100, 100)], [box(0, 500, 100, 600)], []], [100, 100, 100]), 50.0)
    assert need[0, 1] == need[1, 0] == -INF and (need[2] == -INF).all() and (need[:, 2] == -INF).all()


def test_the_clearance_counts_the_diagonal():
    need = fit.clearance(fit.Outlines([[box(0, 0, 100, 100)], [box(0, 130, 100, 300)]], [100, 100]), 50.0)
    assert need[0, 1] == pytest.approx(40)  # 30 above and 40 beside: 50 apart


def test_a_mouth_is_open_to_the_shorter_lip():
    """A C (stem to x = 10, upper lip to 60, lower lip to 50) beside a dash, a tall bar and itself, on five rows."""
    none = np.nan
    high = np.array([[50, 10, 10, 10, 60], [none, none, 40, none, none], [20, 20, 20, 20, 20], [none] * 5, [none, none, none, 30, 30]], dtype=float)
    low = np.array([[0, 0, 0, 0, 0], [none, none, 5, none, none], [2, 2, 2, 2, 2], [none] * 5, [none, none, none, 1, 1]], dtype=float)
    high, low = np.where(np.isnan(high), -INF, high), np.where(np.isnan(low), INF, low)
    got = fit.mouths(high, low, [70, 45, 22, 30, 33])
    assert got[0].tolist() == [-INF, 50 - 70 - 5, -INF, -INF, -INF]  # the bar and the quote reach past a lip
    turned = fit.mouths(-low, -high, [0] * 5)  # the mirror image: the dash first
    assert turned[1].tolist() == [-5 + 50, -INF, -5 + 20, -INF, -INF]


# --- solve


def test_a_fractional_value_is_lowered_in_one_pass():
    """Lowering from 28.125 to a need of 27.3 is what a search by whole midpoints never ended on."""
    seed = np.array([[28.125, 28.125, 28.125], [131.5, 131.5, 131.5]])
    aim = np.array([[27.3] * NINE, [12.0] * NINE])
    found, moved = fit.solve(seed, aim - 10, aim, np.full((2, NINE), 20.0))
    assert moved.all()
    assert (found == np.round(found)).all()
    assert (found[0] >= 27.3).all() and (found[0] <= 29).all()  # the floor holds it, past its limit
    assert (fit.statics_of(found[1]) <= 20).all()


def test_a_pair_that_holds_every_rule_keeps_its_value_fraction_and_all():
    seed = np.array([[-12.4, 3.6, 41.2]])
    found, moved = fit.solve(seed, bounds(-40), bounds(-30), bounds(90))
    assert not moved.any() and (found == seed).all()


def test_a_second_fit_changes_nothing():
    rng = np.random.default_rng(3)
    seed, clear, limit = random_cases(rng, 400)
    once, moved = fit.solve(seed, clear, clear + 8, limit)
    twice, again = fit.solve(once, clear, clear + 8, limit)
    assert moved.sum() > 200 and (once == twice).all()


def random_cases(rng, n):
    middle = np.linspace(-1, 1, NINE)
    clear = rng.uniform(-60, 60, (n, 1)) + rng.uniform(-20, 20, (n, 1)) * middle + rng.uniform(-6, 6, (n, NINE))
    limit = clear + rng.uniform(-20, 90, (n, 1))
    limit[rng.random(n) < 0.3] = INF
    return np.round(rng.uniform(-80, 120, (n, 3)) * 4) / 4, clear, limit


def alone(seed, lower):
    """How far each master may open: to the first whole number at which it holds every lower bound with the other two where they start, or at
    their own lower bounds where those are higher."""
    share = np.array([fit.shares(w) for w in fit.PLACES])[: len(lower)]
    start = np.ceil(np.maximum(seed, lower[MASTER]) - 1e-9)
    out = []
    for m in range(3):
        triple = start.copy()
        while ((share @ triple < lower - 1e-6) & (share[:, m] > 0)).any():
            triple[m] += 1
        out.append(triple[m])
    return np.array(out)


@pytest.mark.parametrize("places", [fit.WEIGHTS, fit.PLACES], ids=["statics", "and between"])
def test_the_solution_is_the_best_of_every_whole_number_triple(places):
    """Against a full search: the least kerning past the limits, then the least change."""
    rng = np.random.default_rng(11)
    share = np.array([fit.shares(w) for w in places])
    n = 60
    middle = share @ (-1, 0, 1)
    clear = rng.uniform(-6, 6, (n, 1)) + rng.uniform(-4, 4, (n, 1)) * middle + rng.uniform(-3, 3, (n, len(places)))
    limit = clear + rng.uniform(-3, 14, (n, 1))
    seed = np.round(rng.uniform(-9, 9, (n, 3)) * 2) / 2
    aim = clear + 2
    found, moved = fit.solve(seed, clear, aim, limit)
    assert moved.sum() > 40
    grid = np.array(list(itertools.product(range(-22, 23), repeat=3)), dtype=float)
    values = grid @ share.T
    is_master = np.array([w in fit.MASTERS for w in places])
    for p in np.nonzero(moved)[0]:
        now = share @ seed[p]
        margin = np.where(is_master & (seed[p] == np.round(seed[p])).all(), 0, 0.5)
        short = now - margin < clear[p]
        lower = np.where(short, aim[p], np.minimum(now, aim[p]))
        upper = limit[p] - np.where(is_master, 0, 0.5)
        held = (values >= lower - 1e-6).all(axis=1)
        held &= (grid <= alone(seed[p], lower)).all(axis=1)
        past = np.round(np.maximum(values - upper, 0).sum(axis=1), 3)
        change = np.abs(grid - seed[p]).sum(axis=1)
        best = min(zip(past[held], change[held]))
        mine = np.round(np.maximum(share @ found[p] - upper, 0).sum(), 3), np.abs(found[p] - seed[p]).sum()
        assert (share @ found[p] >= lower - 1e-6).all()
        assert mine == pytest.approx(best, abs=2e-3), (p, seed[p], found[p])


def test_a_middle_weight_is_not_paid_for_twice():
    """SemiBold needs 40 more than its masters. Adding 40 to both Regular and Black is far more than it takes past the limit."""
    need = bounds(0)
    need[0, fit.WEIGHTS.index("SemiBold")] = 40
    found, _ = fit.solve(np.zeros((1, 3)), need, need, bounds(10))
    value = fit.statics_of(found)[0]
    assert value[fit.WEIGHTS.index("SemiBold")] >= 40
    assert found[0, 1] + found[0, 2] < 80 and found[0, 0] == 0


def test_the_floor_and_the_body_gap_win_over_the_limit():
    found, _ = fit.solve(np.zeros((2, 3)), np.array([[50.0] * NINE, [-90.0] * NINE]), np.array([[60.0] * NINE, [-80.0] * NINE]),
                         np.full((2, NINE), 20.0), np.array([[-INF] * NINE, [33.0] * NINE]))
    assert found.tolist() == [[60, 60, 60], [33, 33, 33]]


def test_a_pair_over_its_limit_is_lowered_to_the_limit_and_no_further():
    found, _ = fit.solve(np.full((1, 3), 200.0), bounds(-50), bounds(-40), bounds(70.5))
    assert found.tolist() == [[70, 70, 70]]


def test_a_limit_pulls_a_pair_to_its_stop_and_leaves_one_that_stands_past_it():
    seed = np.array([[0.0] * 3, [-300.0] * 3, [-300.0] * 3])
    floor = np.array([[-INF] * NINE, [-INF] * NINE, [-100.0] * NINE])
    found, _ = fit.solve(seed, floor, floor + 10, np.full((3, NINE), -500.0), None, np.full((3, NINE), -120.0))
    assert found.tolist() == [[-120] * 3, [-300] * 3, [-90] * 3]  # the last one is under its floor: the stop asks for nothing more


def test_a_limit_that_jumps_pulls_a_master_no_further_than_the_next_weight():
    """`h’` in the upright: at Thin the quote ends above the arch, so its white is measured to the ascender and the limit drops by 486 units.
    The second pair changes evenly; the third shares a height at Regular only; the fourth jumps after Regular; the fifth
    jumps down after Thin, which holds nothing, and before Black."""
    none = np.inf
    limit = np.array([[-522, -36, 15, 44, 61, 77, 95, 102, 103], [-80, -40, 0, 40, 70, 100, 130, 160, 190], [none, none, none, -90, none, none, none, none, none],
                      [-637, -633, -628, -621, 171, 160, 144, 128, 112], [-200, -330, 0, 0, 0, 0, 0, 150, -80]], dtype=float)
    held = fit.at_jumps(limit)
    assert held[0].tolist() == [-36] + [-none] * 8
    assert held[1].tolist() == [-none] * 9
    assert held[2].tolist() == [-none] * 3 + [none] + [-none] * 5
    assert held[3].tolist() == [-none] * 3 + [171] + [-none] * 5
    assert held[4].tolist() == [-none] * 8 + [150]
    floor = np.full((5, 9), -700.0)
    found, _ = fit.solve(np.array([[-50, -53, -60]] + [[0, 0, 0]] * 4), floor, floor + 10, limit, None, held)
    assert found[0].tolist() == [-50, -53, -60]
    assert found[1].tolist() == [-80, 0, 0]
    assert found[2].tolist() == [0, 0, 0]
    assert found[3, 1:].tolist() == [0, 0] and found[3, 0] <= -621


def test_a_pair_that_only_its_limit_moves_opens_at_no_master():
    """Closing Regular would put ExtraBold under its floor unless Black opened. The limit does not ask for that."""
    floor, limit = bounds(-400), bounds(INF)
    floor[0, fit.WEIGHTS.index("ExtraBold")] = 50
    limit[0, :4] = -100
    found, _ = fit.solve(np.full((1, 3), 100.0), floor, floor, limit)
    assert (found <= 100).all() and fit.statics_of(found)[0, fit.WEIGHTS.index("ExtraBold")] >= 50


def test_no_master_opens_to_let_another_close():
    """SemiBold is 5 short, and Thin and Regular are far over their limits. Closing Regular would take 70 of them away, but SemiBold would have
    to be held up by Black. Black stays where it has to be for SemiBold alone."""
    floor, limit = bounds(-400), bounds(INF)
    at = fit.WEIGHTS.index("SemiBold")
    floor[0, at], limit[0, :4] = 5, -200
    found, _ = fit.solve(np.zeros((1, 3)), floor, floor, limit)
    assert fit.statics_of(found)[0, at] >= 5
    assert found[0, 2] <= np.ceil(5 / fit.shares("SemiBold")[2])
    assert found[0, 1] >= -1 and found[0, 0] <= -200


def test_a_floor_between_two_statics_is_held():
    floor = np.full((1, len(fit.PLACES)), -400.0)
    floor[0, fit.PLACES.index("650")] = 12
    found, moved = fit.solve(np.zeros((1, 3)), floor, floor + 1.5, np.full(floor.shape, INF))
    assert moved.all()
    value = fit.statics_of(found, fit.PLACES)[0]
    assert 13.5 <= value[fit.PLACES.index("650")] < 15
    assert value[fit.PLACES.index("650")] == pytest.approx((value[fit.WEIGHTS.index("SemiBold")] + value[fit.WEIGHTS.index("Bold")]) / 2)


def test_a_fraction_that_rounds_past_its_limit_is_moved():
    found, moved = fit.solve(np.full((1, 3), 12.6), bounds(-40), bounds(-30), bounds(12.8))
    assert moved.all() and (np.floor(fit.statics_of(found) + 0.5) <= 12.8).all()


# --- encode


NAMES = [f"a{i}" for i in range(7)] + ["x", "y"]
GROUPS = {"public.kern1.a": ["a0", "a1", "a2", "a3"], "public.kern1.b": ["a4", "a5"], "public.kern2.a": ["a0", "a1", "a2"],
          "public.kern2.c": ["a3", "a4", "a5", "a6"], "public.kern2.empty": []}


def test_every_value_comes_back_from_the_entries():
    rng = np.random.default_rng(5)
    for odd in (0.0, 0.1, 0.5, 0.95):
        values = np.zeros((3, len(NAMES), len(NAMES)))
        for first in range(len(NAMES)):  # values by group, with a share of odd ones
            for second in range(len(NAMES)):
                values[:, first, second] = [(first // 4) * 10 - (second // 3) * 7, (second // 3) * 5, -(first // 4) * 3.25]
        odd_ones = rng.random(values.shape[1:]) < odd
        values[:, odd_ones] = rng.integers(-40, 40, (3, odd_ones.sum()))
        encoded = fit.encode(values, GROUPS, NAMES)
        assert len({tuple((a, b) for a, row in k.items() for b in row) for k in encoded}) == 1, "the masters differ in their keys"
        for master, kerning in enumerate(encoded):
            assert (fit.effective(kerning, GROUPS, NAMES) == values[master]).all(), (odd, master)


def test_a_zero_in_a_kerned_group_pair_keeps_its_own_entry():
    values = np.zeros((1, len(NAMES), len(NAMES)))
    values[0][np.ix_([0, 1, 2, 3], [0, 1, 2])] = -30
    values[0, 2, 1] = 0
    kerning, = fit.encode(values, GROUPS, NAMES)
    assert kerning == {"public.kern1.a": {"public.kern2.a": -30}, "a2": {"a1": 0}}


def test_a_line_of_exceptions_is_one_entry():
    values = np.zeros((1, len(NAMES), len(NAMES)))
    values[0][np.ix_([0, 1, 2, 3], [3, 4, 5, 6])] = 12
    values[0][1, 3:7] = 50
    kerning, = fit.encode(values, GROUPS, NAMES)
    assert kerning == {"public.kern1.a": {"public.kern2.c": 12}, "a1": {"public.kern2.c": 50}}


def test_a_line_that_keeps_the_group_value_anywhere_gets_no_entry_of_its_own():
    """Of the pairs of a line entry each is stored in the font, so only the three odd pairs may be."""
    values = np.zeros((1, len(NAMES), len(NAMES)))
    values[0][np.ix_([0, 1, 2, 3], [3, 4, 5, 6])] = 12
    values[0][1, 3:6] = 50
    values[0][7, 0:2] = 9  # and beside a glyph of no group, zero is what no entry gives
    kerning, = fit.encode(values, GROUPS, NAMES)
    assert kerning == {"public.kern1.a": {"public.kern2.c": 12}, "a1": {"a3": 50, "a4": 50, "a5": 50}, "x": {"a0": 9, "a1": 9}}
    assert fit.glyph_pairs(kerning, GROUPS, NAMES) == 5


def test_a_font_holds_the_pairs_of_a_line_entry_one_by_one():
    kerning = {"public.kern1.a": {"public.kern2.a": 1, "a1": 2}, "a2": {"public.kern2.c": 3, "a4": 4}, "x": {"public.kern2.a": 1}}
    assert fit.glyph_pairs(kerning, GROUPS, NAMES) == 4 + 4 + 3


def test_the_entries_resolve_as_the_compiler_resolves_them():
    kerning = {"public.kern1.a": {"public.kern2.a": 1, "a1": 2}, "a2": {"public.kern2.a": 3, "a2": 4}}
    got = fit.effective(kerning, GROUPS, NAMES)
    assert got[0, 0] == 1 and got[0, 1] == 2 and got[2, 1] == 3 and got[2, 2] == 4 and got[5, 0] == 0


# --- the pairs out of scope


def test_a_pair_out_of_scope_is_fitted_where_its_group_pair_is_kerned():
    """`a2` before `a1` and both `a5` pairs are out of scope. `x` before `y` is too, but nothing near it is kerned; it shares the value of `a2 a1`."""
    import fit_kerning

    slant = object.__new__(fit_kerning.Slant)
    slant.source, slant.names, slant.groups = NAMES, NAMES, GROUPS
    count = len(NAMES)
    slant.pairs, slant.columns = np.zeros((count, count), dtype=bool), np.zeros((count, count), dtype=bool)
    slant.pairs[np.ix_(range(5), range(7))] = True
    slant.pairs[2, 1] = False
    slant.like = np.arange(count * count).reshape(count, count)
    values = np.zeros((3, count, count))
    values[0, 0, 0] = -30  # group a before group a
    values[1, 4, 4] = 8  # group b before group c
    slant.first, slant.second = np.nonzero(slant.pairs)
    before = values.copy()
    pairs = lambda: sorted(zip(*(x.tolist() for x in slant.followers(values))))
    assert pairs() == [(2, 1), (5, 3), (5, 4), (5, 5), (5, 6)]
    slant.like[7, 7] = slant.like[2, 1]
    assert pairs() == [(2, 1), (5, 3), (5, 4), (5, 5), (5, 6), (7, 7)]
    assert (values == before).all()


def test_a_marked_pair_is_fitted_again_when_its_base_pair_came_later():
    """Glyph 2 is glyph 0 with a mark. The pair 0, 1 came after the pair 2, 1 and moved; 3, 1 shares the value of 2, 1; 4, 1 leans on nothing."""
    import fit_kerning

    slant = object.__new__(fit_kerning.Slant)
    slant.pairs = np.zeros((5, 5), dtype=bool)
    slant.base = np.array([0, 1, 0, 3, 4])
    slant.ruled = np.zeros((5, 5), dtype=bool)
    slant.ruled[2, 1] = True
    slant.like = np.arange(25).reshape(5, 5)
    slant.like[3, 1] = slant.like[2, 1]
    slant.first, slant.second = np.array([4, 2, 3, 0]), np.array([1, 1, 1, 1])
    slant.held = slant.held_to = np.zeros(0, dtype=np.int64)
    slant.before, values = np.zeros((3, 5, 5)), np.zeros((3, 5, 5))
    assert slant.leaning(values, 3).tolist() == []
    values[2, 0, 1] = 126
    assert slant.leaning(values, 3).tolist() == [1, 2]


def fitted(seed, limit, stop, limited="all"):
    """The three values `Slant.fit_block` gives one plain pair with room to spare."""
    import fit_kerning

    slant = object.__new__(fit_kerning.Slant)
    slant.like = np.arange(4).reshape(2, 2)
    slant.limited = limited
    slant.moved, slant.joined = np.zeros(1, dtype=bool), np.zeros((1, 17))
    slant.first, slant.second = np.array([0]), np.array([1])
    slant.bounds = lambda pairs: (np.full((1, 17), -700.0), np.full((1, 17), -690.0), np.array([limit + [np.inf] * 8], dtype=float))
    slant.stop = lambda pairs: np.full((1, 9), float(stop))
    values = np.zeros((3, 2, 2))
    values[:, 0, 1] = seed
    slant.fit_block(np.array([0]), values, False)
    return values[:, 0, 1].tolist()


def test_the_white_inside_a_mouth_is_not_space_between_two_glyphs():
    """`c-` at Thin: 1,012 units from the dash to the back of the bowl and 225 to the lips, and a limit of 448. Then a dash 500 from the lips,
    a pair with no mouth, and one the limit does not measure though it has a mouth."""
    white, mouth = np.array([[1012.0], [1300.0], [600.0], [np.inf]]), np.array([[-225.0], [-500.0], [-np.inf], [-225.0]])
    raw = 448 - white
    raw[3] = np.inf
    assert fit.limits_at_the_lips(raw, 448.0, mouth).tolist() == [[223.0], [-52.0], [-152.0], [np.inf]]


def test_the_fit_measures_a_dash_before_a_mouth_from_the_lips():
    import fit_kerning

    slant = object.__new__(fit_kerning.Slant)
    slant.data, slant.free, slant.share = [{"word": 896}] * 9, np.zeros((2, 2), dtype=bool), np.full((2, 2), 0.5)
    cells = {"white": 1012.0, "mouth": -225.0}
    slant.at = lambda what, pairs: np.full((1, 9 if what in cells else 17), cells.get(what, -900.0))
    pairs = np.array([0]), np.array([1])
    assert slant.bounds(pairs)[2].tolist() == [[223.0] * 9 + [np.inf] * 8]
    assert slant.limits(pairs)[0].tolist() == [[448.0 - 1012] * 9]  # what K24 measures, for the list of pairs that stay over it


def test_the_fit_holds_a_master_where_its_limit_jumps():
    assert fitted([-50, -53, -60], [-522, -36, 15, 44, 61, 77, 95, 102, 103], -329) == [-50, -53, -60]
    assert fitted([-50, -53, -60], [-522, -500, 15, 44, 61, 77, 95, 102, 103], -329)[0] == -329  # the next weight asks for it too


def test_no_master_closes_far_past_its_own_limit_to_serve_another_weight():
    """Only weights between the masters are far over their limits: a master gives them 50 units past its own limit, or past zero when it has
    none, not all they ask. A second fit gives them no more."""
    none = np.inf
    assert fitted([0, 0, 0], [none, none, none, none, -200, -190, -180, -150, -100], -600) == [0, -50, -150]
    assert fitted([0, 0, 0], [none, none, none, none, -200, -190, -180, none, none], -600) == [0, -50, -50]
    assert fitted([0, -50, -150], [none, none, none, none, -200, -190, -180, -150, -100], -600) == [0, -50, -150]
    assert fitted([-80, 0, 0], [none, -300, -280, none, none, none, none, none, none], -600) == [-80, -50, 0]  # Thin stands past it already


def test_a_limit_on_opened_pairs_takes_back_only_what_kerning_opened():
    """A pair that stands over its limit by the shapes of its letters (`F-`) is left as it is; one that kerning opened goes back to no
    kerning at the most. A second fit changes nothing."""
    def opened(seed, limit):
        return fitted(seed, [limit] * 9, -600, "opened")

    assert opened([-20, -20, -13.125], -330) == [-20, -20, -13.125]
    assert opened([0, -20, -13.125], -330) == [0, -20, -13.125]
    assert opened([0, 0, 179], -330) == [0, 0, 0]
    assert opened([0, 0, 179], 40) == [0, 0, 40]
    assert opened([-60, 30, 179], -330) == [-60, 0, 0]
    assert opened([-60, 0, 0], -330) == [-60, 0, 0]


class Boxes:
    """Stands for the bodies of one static: glyph 1 is glyph 0 with a mark, drawn with a stem 10 units wider. Every advance is 400."""

    names = ["h", "i", "n"]
    ink = {"h": (50, 350), "i": (50, 360), "n": (40, 360)}
    body = type("Metrics", (), {"hm": {n: (400, 0) for n in ink}})

    def shape(self, name):
        left, right = self.ink[name]
        return name, left, [np.array([(0, 0), (right - left, 0), (right - left, 1000), (0, 1000), (0, 0)], dtype=float)]

    def gap(self, first, second, kern):
        return 400 - self.ink[first][1] + kern + self.ink[second][0]


def test_a_body_drawn_unlike_its_base_keeps_the_gap_of_the_base_pair():
    import fit_kerning

    slant = object.__new__(fit_kerning.Slant)
    slant.names, slant.italic, slant.exact, slant._apart = Boxes.names, False, 0, {}
    slant.base = np.array([0, 0, 2])
    slant.ruled = np.zeros((3, 3), dtype=bool)
    slant.ruled[1, 2] = True
    slant.advance = np.full((9, 3), 400.0)
    # both stems are set by their left edges, so the marked one looks as far from the next letter as its base
    slant.edges = slant.base_edges = np.array([[(50, 350), (50, 350), (40, 360)]] * 9, dtype=float)
    slant.bodies = lambda w: Boxes()
    slant.held = slant.held_to = np.zeros(0, dtype=np.int64)
    values = np.zeros((3, 3, 3))
    values[:, 0, 2] = -20
    pairs = np.array([1]), np.array([2])
    least = slant.least(pairs, values, values[:, pairs[0], pairs[1]].T, np.full((1, 9), np.inf))
    gap = Boxes().gap("h", "n", -20)
    assert all(gap - 1 - 1e-6 <= Boxes().gap("i", "n", k) <= gap + 1e-6 for k in least[0]), least


# --- a mark typed after the second glyph


T = [box(200, 0, 300, 1400), box(0, 1300, 500, 1400)]  # a stem and an arm; the advance is 500
SMALL = [box(50, 0, 350, 1000)]
GRAVE = [box(0, 0, 150, 220)]  # stands at (150, 1100) from the small letter: its top is beside the arm


def test_a_capital_is_measured_against_the_marks_typed_after_the_next_letter():
    """The small letter goes under the arm, up to the stem; the grave typed after it meets the arm 100 units earlier."""
    alone = fit.clearance(fit.Outlines([T, SMALL], [500, 400]), 30.0)[0, 1]
    assert alone == pytest.approx(300 + 30 - 500 - 50)
    mark = [c + (150, 1100) for c in GRAVE]
    with_mark = fit.clear_of_marks(T, 500, mark, 30.0)
    assert with_mark == pytest.approx(500 + 30 - 500 - 150)
    assert distance(T, mark, 500 + with_mark) == pytest.approx(30)
    assert fit.clear_of_marks(T, 500, [c + (150, 1100 - 400) for c in GRAVE], 30.0) == pytest.approx(300 + 30 - 500 - 150)  # under the arm


def test_the_fit_takes_the_bound_of_a_typed_mark_from_the_shaped_sequence():
    """Glyphs: 0 the capital, 1 its helper, 2 the small letter, 3 the grave, 4 an acute that stands 40 units farther right. A sequence of
    two glyphs gives no bound; the mark is taken where the shaper puts it, whatever the kerning of the pair; of two sequences with one
    pair the one that needs more kerning counts."""
    import fit_kerning

    contours = {0: T, 1: T, 2: SMALL, 3: GRAVE, 4: GRAVE}
    advance = [500, 500, 400, 0, 0]
    shaped = {
        "Ts": [(0, 0, 0), (2, 500 - 180, 0)],
        "Ts`": [(1, 0, 0), (2, 500 + 13, 0), (3, 500 + 13 + 150, 1100)],
        "Ts´": [(1, 0, 0), (2, 500 + 13, 0), (4, 500 + 13 + 190, 1100)],
        "Tṣ´": [(0, 0, 0), (2, 500, 0), (4, 500 + 190, 1100), (3, 500 + 150, -300)],
    }
    pairs, floor, aim = fit_kerning.typed_bounds(contours, advance, lambda text, features: shaped[text], [(t, {}) for t in shaped], 30.0, 40.0)
    assert pairs.tolist() == [[0, 2], [1, 2]]
    assert floor.tolist() == pytest.approx([-160, -120]) and aim.tolist() == pytest.approx([-150, -110])


# --- a pair held to the value of another


def held(seeds, holds, tied=(), later=()):
    """The values of a fit of the pairs `_` (glyph 0) and each other glyph, from `seeds` per second glyph. `_S` (0, 1) is 30 units under its
    floor at every weight and no other pair is near anything. `holds`: (second glyph, second glyph of the pair it is held to); `tied`:
    (second glyph, second glyph of the pair whose value it shares); `later`: the second glyphs of pairs that come into the fit after the
    rest, as the pairs out of scope do."""
    import fit_kerning

    count = len(seeds)
    slant = object.__new__(fit_kerning.Slant)
    slant.names, slant.italic, slant.limited = [str(i) for i in range(count)], False, "all"
    slant.base, slant.marked = np.arange(count), np.zeros(count, dtype=bool)
    slant.ruled = np.zeros((count, count), dtype=bool)
    slant.edges = slant.base_edges = np.zeros((9, count, 2))
    slant.advance = np.zeros((9, count))
    slant.like = np.arange(count * count).reshape(count, count)
    for one, other in tied:
        slant.like[0, one] = slant.like[0, other]
    slant.pairs, slant.columns = np.zeros((count, count), dtype=bool), np.zeros((count, count), dtype=bool)
    slant.pairs[0, [g for g in range(1, count) if g not in later]] = True
    slant.first, slant.second = np.nonzero(slant.pairs)
    slant.followers = lambda values: (np.zeros(len(later), dtype=int), np.array(later, dtype=int))
    slant.hold(np.array([one for one, _ in holds], dtype=np.int64), np.array([other for _, other in holds], dtype=np.int64))

    def bounds(pairs):
        floor = np.where((pairs[0] == 0) & (pairs[1] == 1), -40.0, -700.0)[:, None] * np.ones((1, 17))
        return floor, floor + 10, np.full((len(pairs[0]), 17), np.inf)

    slant.bounds, slant.stop = bounds, lambda pairs: np.full((len(pairs[0]), 9), -np.inf)
    slant.before = np.zeros((3, count, count))
    for g, seed in enumerate(seeds):  # one value for the three masters, or one each
        slant.before[:, 0, g] = seed
    return slant.run()[:, 0, :].T.tolist()


def test_a_letter_with_a_mark_kerns_no_tighter_than_its_base_letter_after_an_underscore():
    """`_S` opens from -70 to its aim, -30. `_Ş` (glyph 2) stood 20 units tighter and has the underscore under its cedilla, far from its own
    floor: it follows `_S` to the unit, at every master. `_Š` (3) stands wider already and stays; `_Ś` (4) is held to nothing."""
    values = held([0, -70, -90, [-20, -10, 0], -90], holds=[(2, 1), (3, 1)])
    assert values[1] == [-30, -30, -30]
    assert values[2] == [-30, -30, -30]
    assert values[3] == [-20, -10, 0]
    assert values[4] == [-90, -90, -90]


def test_a_pair_one_unit_tighter_than_its_base_letter_is_moved():
    """The compiled values are compared with no unit to spare, so one unit under is under."""
    assert held([0, -30, -31, -30], holds=[(2, 1), (3, 1)])[2:] == [[-30, -30, -30], [-30, -30, -30]]
    assert held([0, -30, [-30, -31, -30]], holds=[(2, 1)])[2] == [-30, -30, -30]


def test_pairs_of_one_value_follow_the_base_letter_together():
    """A typed letter shares the value of the precomposed one (3 of 2): both come after the base pair, and neither is fitted apart."""
    values = held([0, -70, -90, -90], holds=[(2, 1)], tied=[(3, 2)])
    assert values[2] == values[3] == [-30, -30, -30]


def test_a_pair_held_to_one_that_is_held_too_comes_last():
    values = held([0, -70, -90, -90], holds=[(3, 2), (2, 1)])
    assert values[2] == values[3] == [-30, -30, -30]
    with pytest.raises(ValueError, match="ring"):
        held([0, -70, -90, -90], holds=[(3, 2), (2, 3)])


def test_a_pair_held_to_one_that_came_into_the_fit_later_is_fitted_again():
    """`_S` is out of scope and joins the fit after `_Ş`, as a pair in a kerned group pair does."""
    values = held([0, -70, -90], holds=[(2, 1)], later=[1])
    assert values[1] == values[2] == [-30, -30, -30]


def test_a_pair_that_shares_the_value_of_its_base_pair_is_not_held_to_it():
    """Held to its own value it could never close: here both stand over nothing and keep their seed."""
    import fit_kerning

    slant = object.__new__(fit_kerning.Slant)
    slant.like, slant.base, slant.ruled = np.arange(9).reshape(3, 3), np.arange(3), np.zeros((3, 3), dtype=bool)
    slant.like[0, 2] = slant.like[0, 1]
    slant.hold(np.array([2]), np.array([1]))
    assert len(slant.held) == 0 and not slant.turn.any()


def little(folder, measured, near=(), seeds=(), tied=(), holds=(), outside=(), redrawn=(), tabular=(), groups=None):
    """A slant of six glyphs with no word-space limit and no marked letter, as `Slant.__init__` leaves one. Every pair stands 700 units
    clear of its floor but those of `near`: {(first, second): floor as kerning}. `seeds`: {(first, second): value at the three masters},
    0 elsewhere; `tied`: (pair, the pair whose value it shares); `holds`: (pair, the pair it is held to); `outside`: pairs out of scope;
    `redrawn`: glyphs drawn otherwise than in the other slants of a test; `tabular`: pairs of two tabular glyphs, which are never kerned. `measured` names the measurement, whose files go to `folder`."""
    import fit_kerning

    count = 6
    slant = object.__new__(fit_kerning.Slant)
    slant.names = slant.source = [str(i) for i in range(count)]
    slant.groups, slant.italic, slant.limited = groups or {}, False, "all"
    slant.base, slant.marked = np.arange(count), np.zeros(count, dtype=bool)
    slant.ruled, slant.free, slant.columns, slant.column, slant.slash = (np.zeros((count, count), dtype=bool) for _ in range(5))
    slant.edges = slant.base_edges = np.zeros((9, count, 2))
    slant.advance = np.zeros((9, count))
    slant.sig = np.array([["new" if g in redrawn else "old" for g in range(count)]] * 9)
    slant.word, slant.data = np.full(9, 500.0), [{"word": 500.0}] * 9
    slant.share = np.full((count, count), np.inf)
    clear = np.full((count, count), -700.0, dtype=np.float32)
    for pair, floor in dict(near).items():
        clear[pair] = floor
    statics = {"clear": clear, "aim": clear + 10, "white": np.full((count, count), 100.0), "mouth": np.zeros((count, count), dtype=np.float32)}
    slant._matrices = [dict(statics) for _ in fit.WEIGHTS] + [{"clear": clear, "aim": clear + 10} for _ in fit.BETWEEN]
    slant.files = [f"{place}-{measured}.npz" for place in fit.PLACES]
    for file, matrices in zip(slant.files, slant._matrices):
        np.savez(folder / file, typed=np.zeros((0, 2), dtype=np.int64), typed_clear=np.zeros(0), typed_aim=np.zeros(0), **matrices)
    number = lambda pair: pair[0] * count + pair[1]
    slant.like = np.arange(count * count).reshape(count, count)
    for pair, other in tied:
        slant.like[pair] = slant.like[other]
    slant.before = np.zeros((3, count, count))
    for pair, seed in dict(seeds).items():
        slant.before[:, pair[0], pair[1]] = seed
    slant.pairs = np.ones((count, count), dtype=bool)
    for pair in outside:
        slant.pairs[pair] = False
    for pair in tabular:
        slant.columns[pair] = True
    slant.first, slant.second = np.nonzero(slant.pairs & ~slant.columns)
    slant._bodies, slant._apart = {}, {}
    slant.hold(np.array([number(p) for p, _ in holds], dtype=np.int64), np.array([number(o) for _, o in holds], dtype=np.int64))
    slant.scope = slant.pairs.copy()
    return slant


def little_fit(folder, earlier=None, **how):
    """(the slant after its fit, its rows of `left`, what it keeps for the next fit); `earlier`: what an earlier fit kept, to go on from."""
    slant = little(folder, **how)
    if earlier is not None:
        slant.kept = earlier
        slant.only, slant.why = slant.changed(earlier, folder)
    slant.run()
    rows = slant.left()
    np.savez_compressed(folder / "state.npz", **slant.state(rows))
    return slant, [(w, rule, reason, int(a), int(b), float(units)) for w, rule, reason, a, b, units in rows], dict(np.load(folder / "state.npz"))


NEAR = {(0, 1): -40.0, (4, 5): -20.0}
SEEDS = {(0, 1): -70, (0, 2): -90, (2, 3): -70, (4, 5): -70, (5, 1): -900, (3, 3): -900, (1, 1): -900, (5, 3): -900}
FIRST = dict(measured="first", near=NEAR, seeds=SEEDS, holds=[((0, 2), (0, 1))], outside=[(5, 1), (5, 2), (5, 3), (3, 3)], tabular=[(1, 1)], groups={"public.kern1.G": ["0", "5"]})
# what differs after the first fit (in one case, from another first fit), and the pairs that must then be fitted again
CHANGES = {
    "nothing": ({}, []),
    "a measured distance": (dict(measured="second", near={**NEAR, (2, 3): -40.0}), [(2, 3)]),
    "a value in the sources": (dict(seeds={**SEEDS, (3, 4): -900}), [(3, 4)]),
    "a value shared with another pair": (dict(tied=[((0, 3), (0, 1))], seeds={**SEEDS, (0, 3): -70}), [(0, 1), (0, 2), (0, 3)]),
    "a value no longer shared": (dict(tied=[]), [(0, 1), (0, 2), (0, 3)], dict(measured="tied", near={**NEAR, (0, 3): -20.0}, tied=[((0, 3), (0, 1))], seeds={**SEEDS, (0, 3): -70})),
    "the pair another is held to": (dict(measured="second", near={**NEAR, (0, 1): -20.0}), [(0, 1), (0, 2)]),
    "a pair that is held to another": (dict(holds=[((0, 2), (0, 1)), ((3, 5), (4, 5))], seeds={**SEEDS, (3, 5): -90}), [(3, 5)]),
    "a pair held to another pair than before": (dict(holds=[((0, 2), (4, 5))]), [(0, 2)]),
    "a pair that comes into scope": (dict(outside=[(5, 1), (5, 2), (5, 3)]), [(3, 3)]),
    "a pair out of scope in a kerned group pair": (dict(measured="second", near={**NEAR, (5, 1): -400.0}), [(5, 1)]),
    "a group pair that is kerned now": (dict(seeds={**SEEDS, (0, 3): -50}), [(0, 3)]),
    "a redrawn glyph": (dict(redrawn=[3]), [(a, b) for a in range(6) for b in range(6) if 3 in (a, b)]),
}


@pytest.mark.parametrize("applied", [False, True], ids=["sources as before", "sources with the first fit"])
@pytest.mark.parametrize("change", CHANGES)
def test_a_fit_of_the_pairs_a_change_touches_gives_what_a_fit_of_every_pair_gives(tmp_path, change, applied):
    """After a fit, something changes: a measured distance, a value, a tie, a hold, the scope, a glyph. The next fit takes up only the pairs
    the change touches and gives the values, the broken rules and the rows that a fit of every pair gives. It does so whether the sources
    took the values of the first fit or still hold the old ones, where a pair no change touches was moved by the first fit."""
    planted, again, *other = CHANGES[change]
    start = {**FIRST, **(other[0] if other else {})}
    first, _, kept = little_fit(tmp_path, **start)
    if not other:
        assert first.values[:, [0, 0, 4, 5, 5], [1, 2, 5, 1, 3]].tolist() == [[-30, -30, -10, -690, -900]] * 3  # `(5, 3)`: out of scope, in no kerned group pair
    how = {**start, **planted}
    if applied:
        seeds = {pair: first.values[:, pair[0], pair[1]] for pair in zip(*np.nonzero((first.values != 0).any(axis=0)))}
        how["seeds"] = {**seeds, **{pair: seed for pair, seed in how["seeds"].items() if start["seeds"].get(pair) != seed}}
    every, every_rows, every_kept = little_fit(tmp_path, **how)
    assert len(every_rows) == 17 and every_rows[0][1:5] == ("floor", "tabular", 1, 1)  # the tabular pair, under its floor at every place
    some, some_rows, some_kept = little_fit(tmp_path, earlier=kept, **how)
    assert some.why is None
    moved = set(zip(*np.nonzero((first.values != first.before).any(axis=0)))) if applied else set()  # their values in the sources are new
    assert set(zip(*np.nonzero(some.only))) >= set(again) and some.only.sum() <= len(set(again) | moved) + (3 if applied else 0)
    assert np.array_equal(some.values, every.values) and np.array_equal(some.broke, every.broke) and np.array_equal(some.pairs, every.pairs)
    assert some_rows == every_rows
    # and it keeps for the next fit what the fit of every pair keeps, to the order of the rows
    assert sorted(some_kept) == sorted(every_kept) and all(np.array_equal(some_kept[key], every_kept[key]) for key in every_kept)
    if change not in ("nothing", "a redrawn glyph") and not (applied and change == "a value no longer shared"):
        assert not np.array_equal(every.values, first.values)


def test_a_fit_of_a_part_keeps_its_rows_in_the_order_of_a_fit_of_every_pair(tmp_path):
    """Two pairs break a rule. A redrawn glyph has the first of them fitted again, and the other keeps its rows from the fit before. The
    rows, and all that the fit keeps for the next one, are those of a fit of every pair, row for row: neither the written table nor a
    later fit depends on which fit found a row."""
    start = {**FIRST, "tabular": [(1, 1), (2, 2)], "seeds": {**SEEDS, (2, 2): -900}}
    _, _, kept = little_fit(tmp_path, **start)
    how = {**start, "redrawn": [1]}
    every, every_rows, every_kept = little_fit(tmp_path, **how)
    some, some_rows, some_kept = little_fit(tmp_path, earlier=kept, **how)
    assert some.why is None and some.again[1, 1] and not some.again[2, 2]
    assert [row[3:5] for row in every_rows[:2]] == [(1, 1), (2, 2)] and len(every_rows) == 34
    assert some_rows == every_rows
    assert sorted(some_kept) == sorted(every_kept) and all(np.array_equal(some_kept[key], every_kept[key]) for key in every_kept)


def test_a_fit_goes_on_from_an_earlier_one_only_under_the_same_rules(tmp_path):
    """Other glyphs, groups, limits or solver code: every pair is fitted again, and the fit says why."""
    _, _, kept = little_fit(tmp_path, **FIRST)
    slant = little(tmp_path, **{**FIRST, "groups": {"public.kern1.G": ["0", "4"]}})
    assert slant.changed(kept, tmp_path) == (None, "the glyphs, the groups or the rules differ from the earlier fit")
    slant = little(tmp_path, **FIRST)
    slant.word = np.full(9, 501.0)
    assert slant.changed(kept, tmp_path) == (None, "the word space differs from the earlier fit")
    slant = little(tmp_path, **{**FIRST, "measured": "second"})
    (tmp_path / "Regular-first.npz").unlink()
    assert slant.changed(kept, tmp_path) == (None, "a measurement of the earlier fit is gone (Regular-first.npz)")


def test_the_typed_marks_measured_before_are_not_measured_again(monkeypatch):
    import fit_kerning

    contours = {0: [np.array([[0.0, 0.0], [100.0, 0.0], [100.0, 700.0], [0.0, 700.0]])], 1: [np.array([[0.0, 0.0], [100.0, 0.0], [100.0, 500.0], [0.0, 500.0]])],
                2: [np.array([[-80.0, 600.0], [20.0, 600.0], [20.0, 660.0], [-80.0, 660.0]])]}
    shaped = {"ab`": [(0, 0, 0), (1, 100, 0), (2, 100, 0)]}
    args = contours, {0: 100.0, 1: 100.0, 2: 0.0}, lambda text, features: shaped[text], [(t, {}) for t in shaped], 30.0, 40.0
    used = {}
    first = fit_kerning.typed_bounds(*args, used=used)
    assert len(used) == 2
    monkeypatch.setattr(fit_kerning.fit, "clear_of_marks", None)  # nothing is left to measure
    second = fit_kerning.typed_bounds(*args, kept=dict(used))
    assert all(np.array_equal(a, b) for a, b in zip(first, second))
    for glyph in (0, 2):  # the capital is redrawn, or the mark: the answers are of no use
        drawn = dict(contours)
        drawn[glyph] = [contours[glyph][0] + (0.0, 10.0)]
        with pytest.raises(TypeError):
            fit_kerning.typed_bounds(drawn, *args[1:], kept=dict(used))


def family_in(folder, name, masters, statics, italic=False):
    """Write the designspace of a family with the masters {style: place} and the statics {style: place}, and its numbers, into `folder`."""
    from fontTools.designspaceLib import AxisDescriptor, DesignSpaceDocument, InstanceDescriptor, SourceDescriptor

    doc = DesignSpaceDocument()
    doc.addAxis(AxisDescriptor(tag="wght", name="Weight", minimum=100, default=400, maximum=700, map=[(100, 100), (400, 360), (700, 700)]))
    for style, place in masters.items():
        doc.addSource(SourceDescriptor(filename=f"{name}-{style.replace(' ', '')}.ufo", styleName=style, location={"Weight": place}))
    doc.addSource(SourceDescriptor(filename=f"{name}-{list(masters)[1].replace(' ', '')}.ufo", layerName="won", location={"Weight": 500}))  # a layer is no master
    for style, place in statics.items():
        doc.addInstance(InstanceDescriptor(styleName=style, location={"Weight": place}))
    doc.write(folder / f"{name}{'-Italic' if italic else ''}.designspace")
    numbers = NUMBERS.read_text().replace("{ Thin = 93.0, Regular = 92.0, Black = 175.0 }", "{ Thin = 80.0, Regular = 70.0, Bold = 60.0 }")
    (folder / "kerning.toml").write_text(numbers.replace("value = 100.0", "value = 90.0"))


def test_the_family_comes_from_its_sources(tmp_path, monkeypatch):
    """Nothing in the fit names a font: the masters, the statics and the weights between them are read from the designspace, the numbers from
    the file beside it. A family the solver cannot take is refused."""
    import conftest

    assert fit.MASTERS == ("Thin", "Regular", "Black") and len(fit.WEIGHTS) == 9 and list(fit.BETWEEN) == [str(w) for w in range(150, 851, 100)]
    statics = {"Thin Italic": 100, "Light Italic": 230, "Italic": 360, "Medium Italic": 500, "Bold Italic": 700}
    try:
        monkeypatch.setattr(conftest, "FAMILY", "Other")
        monkeypatch.setattr(conftest, "SOURCES", tmp_path)
        family_in(tmp_path, "Other", {"Thin Italic": 100, "Italic": 360, "Bold Italic": 700}, statics, italic=True)
        fit_kerning.family(italic=True)
        assert fit.MASTERS == ("Thin", "Regular", "Bold") and fit.WEIGHT == {"Thin": 100, "Light": 230, "Regular": 360, "Medium": 500, "Bold": 700}
        assert fit_kerning.SOURCE == {"Thin": "ThinItalic", "Regular": "Italic", "Bold": "BoldItalic"}
        # halfway as the variable font counts: Thin is 100 and Light 250 there, so 175, which the sources count as 165
        assert fit.BETWEEN == {"175": 165.0, "325": 295.0, "461.765": 430.0, "611.765": 600.0} and fit.PLACES[-1] == "611.765"
        assert fit_kerning.USER["175"] == 175 and abs(fit_kerning.USER["461.765"] - (400 + 523.5294117647059) / 2) < 1e-9
        assert (fit_kerning.REACH, fit.JUMP, fit_kerning.AXIS) == ((80.0, 70.0, 60.0), 90.0, "wght")
        assert np.allclose(fit.statics_of([[10.0, 20.0, 40.0]]), [[10, 15, 20, 20 + 20 * 140 / 340, 40]])
        for masters in ({"Thin": 100, "Bold": 700}, {"Thin": 100, "Regular": 300, "Bold": 700}):  # two masters; a master that is no static
            family_in(tmp_path, "Other", masters, statics)
            with pytest.raises(SystemExit, match="three masters, each at the place of a static"):
                fit_kerning.family()
        family_in(tmp_path, "Other", {"Thin": 100, "Regular": 360, "Bold": 700}, statics)
        (tmp_path / "kerning.toml").write_text(NUMBERS.read_text())  # the numbers of a family with a Black master
        with pytest.raises(SystemExit, match="`kerning.reach` has no value for Bold"):
            fit_kerning.family()
    finally:
        monkeypatch.undo()
        fit_kerning.family()
    assert fit.MASTERS == ("Thin", "Regular", "Black")


def test_a_change_in_the_measuring_package_reaches_the_digest_of_a_fit(tmp_path, monkeypatch):
    """The measures live in the shared package, and the modules of `tests/` only hand them this family's values. So the digest
    of a fit takes the package's own files, and so does the name a measurement is kept under (the next test)."""
    package = tmp_path / "checks"
    package.mkdir()
    (package / "open_pairs.py").write_text("LIMIT = 1\n")
    monkeypatch.setattr(fit_kerning, "PACKAGE", package)
    slant = little(tmp_path, **FIRST)
    code, digest = fit_kerning.measuring_code(), slant.digest()
    assert (fit_kerning.measuring_code(), slant.digest()) == (code, digest)
    (package / "open_pairs.py").write_text("LIMIT = 2\n")
    assert fit_kerning.measuring_code() != code and slant.digest() != digest
    (package / "open_pairs.py").write_text("LIMIT = 1\n")
    (package / "new.py").write_text("")
    assert fit_kerning.measuring_code() != code and slant.digest() != digest


def test_a_place_between_two_statics_is_measured_from_the_variable_font(tmp_path, monkeypatch):
    """The whole of `measure` at one place between two statics, on a small variable font: it runs, its clearance is that of the font at
    that place, and it measures again once the measuring package is another."""
    import conftest
    from fontTools.designspaceLib import AxisDescriptor, DesignSpaceDocument, SourceDescriptor
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.varLib import build

    def master(width, side):
        pen = TTGlyphPen(None)
        for i, point in enumerate([(side, 0), (side, 700), (side + width, 700), (side + width, 0)]):
            (pen.lineTo if i else pen.moveTo)(point)
        pen.closePath()
        builder = FontBuilder(2000, isTTF=True)
        builder.setupGlyphOrder([".notdef", "o"])
        builder.setupCharacterMap({ord("o"): "o"})
        builder.setupGlyf({".notdef": TTGlyphPen(None).glyph(), "o": pen.glyph()})
        builder.setupHorizontalMetrics({".notdef": (500, 0), "o": (2 * side + width, side)})
        builder.setupHorizontalHeader(ascent=1900, descent=-450)
        builder.setupNameTable({"familyName": "Little", "styleName": "Regular"})
        builder.setupOS2()
        builder.setupPost()
        return builder.font

    doc = DesignSpaceDocument()
    doc.addAxis(AxisDescriptor(tag="wght", name="Weight", minimum=100, default=400, maximum=900))
    for place, width, side in ((100, 100, 30), (400, 400, 50), (900, 900, 90)):
        doc.addSource(SourceDescriptor(font=master(width, side), location={"Weight": place}))
    fonts, work = tmp_path / "fonts", tmp_path / "work"
    (fonts / "variable").mkdir(parents=True)
    work.mkdir()
    build(doc)[0].save(fonts / "variable" / conftest.variable_file(False))
    monkeypatch.setattr(conftest, "BUILD", fonts)
    monkeypatch.setattr(conftest, "SOURCES", SOURCES)
    monkeypatch.setattr(fit_kerning, "typed_contexts", lambda: ([], 30.0))
    job = fonts, SOURCES, "250", False, work, None
    file, _ = fit_kerning.measure(job)
    assert fit_kerning.measure(job) == (file, 0.0)  # kept
    data = np.load(file)
    assert data["names"].tolist() == [".notdef", "o"]
    assert float(data["floor"]) == pytest.approx(20, abs=0.01)  # at 250 two of them stand 80 units apart, and the floor is a quarter of that
    assert data["clear"][1, 1] == pytest.approx(20 - 80, abs=0.01)
    assert data["aim"][1, 1] - data["clear"][1, 1] == pytest.approx(fit_kerning.AIM[False], abs=0.01)
    package = tmp_path / "checks"
    package.mkdir()
    monkeypatch.setattr(fit_kerning, "PACKAGE", package)
    assert fit_kerning.measure(job)[0] != file
