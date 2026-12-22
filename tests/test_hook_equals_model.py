"""The hook on `K S k s` is a copy of the hook on `Ư ư` or `Ơ ơ`, at its own size, only moved (rule A, D44).
The hook on the raised `ˢ` is the same copy scaled by one ratio, the height of the superscript over its letter.

The hook's outer tip is the model's points 3 to 5 of the run (the top end, the flat top, the first point of the way
down). In every master the `horncomb.*` glyph holds them scaled by the ratio (1 for the letters) and moved by one
offset, to within one font unit. The points at the join (the start, the inner end, and the split in `K k`) are
placed on the letter's own edges, so the test leaves them to `tests/test_outline_quality.py`.

The hook on `T t` is the model hook drawn as heavy as the letter's bar along its whole length (D44): the stroke that
leaves the bar is as tall as the bar, and the arm is at least as wide as the bar. Its lower and left edges stay where
the placed model hook's are. The hook on the raised `ᵗ` follows the same rule against the raised letter's own bar,
inside the box of the scaled model hook: a tip copied from the model is lighter than the bar and leaves a step.
"""
from pathlib import Path

import pathops
import pytest
import ufoLib2
from fontTools.pens.basePen import BasePen
from fontTools.pens.transformPen import TransformPen
from conftest import ufo_path

MASTERS = ["Thin", "Regular", "Black", "ThinItalic", "RegularItalic", "BlackItalic"]
# host glyph: (horn glyph, model glyph, first point, last point of the hook in the model's contour, index of the model's point 3 in the horn)
HOSTS = {"T": ("horncomb.T", "Uhorn", 4, 11, 3), "K": ("horncomb.K", "Uhorn", 4, 11, 6),
         "t": ("horncomb.t", "uhorn", 6, 13, 3), "k": ("horncomb.k", "uhorn", 6, 13, 6), "tmod": ("horncomb.tmod", "uhorn", 6, 13, 3),
         "S": ("horncomb.S", "Ohorn", 6, 13, 3), "s": ("horncomb.s", "ohorn", 6, 13, 3), "smod": ("horncomb.smod", "ohorn", 6, 13, 3)}
SCALE = {"tmod": 0.624, "smod": 0.624}  # the height of ᵗ ˢ over t s: 0.621 to 0.626 in the six masters
TOLERANCE = 1  # font units
TIP = (3, 4, 5)


@pytest.fixture(scope="module")
def fonts():
    return {m: ufoLib2.Font.open(ufo_path(m)) for m in MASTERS}


def points(glyph):
    """The points of the glyph's first contour (the model's hook is in its first contour)."""
    return [(p.x, p.y, p.type) for p in glyph.contours[0].points]


def tip_misfit(copy, run, scale, at):
    """The tip points of the hook `copy` that are not the model's `run` scaled by `scale` and moved by one offset."""
    dx, dy = copy[at][0] - run[3][0] * scale, copy[at][1] - run[3][1] * scale
    wrong = []
    for i in TIP:
        a, b = copy[at + i - 3], run[i]
        if abs(a[0] - b[0] * scale - dx) > TOLERANCE or abs(a[1] - b[1] * scale - dy) > TOLERANCE or a[2] != b[2]:
            wrong.append((i, a, b))
    return wrong


BAR_HOOKS = ("T", "t", "tmod")
# The left and top edge of the placed model hook on T, t and the raised t, per master (the lower edge is the bar's).
MODEL_LEFT = {"T": {"Thin": 1026, "Regular": 1080, "Black": 1184, "ThinItalic": 1067, "RegularItalic": 1133, "BlackItalic": 1258},
              "t": {"Thin": 549, "Regular": 619, "Black": 752, "ThinItalic": 578, "RegularItalic": 648, "BlackItalic": 783},
              "tmod": {"Thin": 384, "Regular": 412, "Black": 496, "ThinItalic": 477, "RegularItalic": 495, "BlackItalic": 567}}
MODEL_TOP = {"T": {"Thin": 1628, "Regular": 1588, "Black": 1510, "ThinItalic": 1628, "RegularItalic": 1588, "BlackItalic": 1510},
             "t": {"Thin": 1228, "Regular": 1210, "Black": 1175, "ThinItalic": 1228, "RegularItalic": 1210, "BlackItalic": 1176},
             "tmod": {"Thin": 1501, "Regular": 1499, "Black": 1492, "ThinItalic": 1516, "RegularItalic": 1514, "BlackItalic": 1505}}


class Flat(BasePen):
    def __init__(self):
        super().__init__(None)
        self.polys, self.cur = [], []

    def _moveTo(self, p): self.cur = [p]
    def _lineTo(self, p): self.cur.append(p)

    def _curveToOne(self, a, b, c):
        p0 = self.cur[-1]
        for i in range(1, 41):
            t = i / 40
            m = 1 - t
            self.cur.append(tuple(m**3 * p0[k] + 3 * m * m * t * a[k] + 3 * m * t * t * b[k] + t**3 * c[k] for k in (0, 1)))

    def _closePath(self):
        if len(self.cur) > 2:
            self.polys.append(self.cur)
        self.cur = []

    _endPath = _closePath


def path_of(font, name):
    path = pathops.Path()
    font[name].draw(path.getPen(glyphSet=font))
    path.simplify(fix_winding=True)
    return path


def runs(path, at, horizontal):
    """The runs of ink on the line y = at (horizontal) or x = at, as (start, end)."""
    flat = Flat()
    path.draw(flat)
    cuts = []
    for poly in flat.polys:
        for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
            a0, a1, b0, b1 = (y0, y1, x0, x1) if horizontal else (x0, x1, y0, y1)
            if a0 <= at < a1 or a1 <= at < a0:
                cuts.append(b0 + (at - a0) / (a1 - a0) * (b1 - b0))
    cuts.sort()
    return list(zip(cuts[0::2], cuts[1::2]))


def bar_hook_misfit(host, letter, hook, model_top, tolerance=2):
    """What is wrong with the hook `hook` (a pathops path) on `letter` (a path): the stroke that leaves the bar must be
    as tall as the bar, the arm at least as wide, in the list's own words."""
    x0, y0, x1, y1 = letter.bounds
    size = SCALE.get(host, 1.0)  # the raised t is measured at the same places, scaled
    stem = runs(letter, 600 if host == "T" else (y0 if size != 1.0 else 0) + 300 * size, True)[0][0]
    x = (x0 + stem) / 2 if host == "T" else stem - 40 * size
    low, high = runs(letter, x, False)[-1]
    bar_end = runs(letter, (low + high) / 2, True)[-1][1]
    high = runs(letter, bar_end - 10 * size, False)[-1][1]  # the top of the bar at its right-hand end: left of the stem it is a unit or two lower on `t`
    ink = pathops.op(letter, hook, pathops.PathOp.UNION, fix_winding=True)
    leaving = [r for r in runs(ink, bar_end + 8 * size, False) if r[0] <= low + 1 and r[1] >= low + 2]
    wrong = []
    if not leaving or abs(leaving[0][0] - low) > tolerance or abs(leaving[0][1] - high) > tolerance:
        wrong.append(("the stroke leaving the bar is not as tall as the bar", leaving, (low, high)))
    arm = sum(b - a for a, b in runs(hook, high + 0.5 * (model_top - high), True))
    if arm < high - low - tolerance:
        wrong.append(("the arm is thinner than the bar", arm, high - low))
    return wrong, low


@pytest.mark.parametrize("master", MASTERS)
@pytest.mark.parametrize("host", BAR_HOOKS)
def test_the_hook_on_t_is_as_heavy_as_the_bar(fonts, master, host):
    font = fonts[master]
    hook = path_of(font, HOSTS[host][0])
    wrong, low = bar_hook_misfit(host, path_of(font, host), hook, MODEL_TOP[host][master])
    assert not wrong, (master, host, wrong)
    assert abs(hook.bounds[1] - low) <= 1, ("lower edge", master, host)
    assert abs(hook.bounds[0] - MODEL_LEFT[host][master]) <= 1, ("left edge", master, host)


@pytest.mark.parametrize("master", MASTERS)
@pytest.mark.parametrize("host", [h for h in HOSTS if h not in BAR_HOOKS])
def test_hook_is_its_model_only_moved(fonts, master, host):
    horn, model, first, last, at = HOSTS[host]
    copy = points(fonts[master][horn])
    run = points(fonts[master][model])[first:last + 1]
    assert not tip_misfit(copy, run, SCALE.get(host, 1.0), at), (horn, master)


@pytest.mark.parametrize("host", ["smod", "tmod"])
def test_a_raised_hook_at_the_wrong_size_is_found(fonts, host):
    """Planted faults: the full-size hook and a hook scaled by 0.70 must fail where the 0.624 copy passes."""
    horn, model, first, last, at = HOSTS[host]
    run = points(fonts["Regular"][model])[first:last + 1]
    copy = lambda s: [(x * s + 300, y * s + 700, t) for x, y, t in run]
    assert not tip_misfit(copy(0.624), run, 0.624, 3)
    for wrong in (1.0, 0.70):
        assert tip_misfit(copy(wrong), run, 0.624, 3), wrong


@pytest.mark.parametrize("host", ["T", "K"])
def test_a_scaled_letter_hook_is_found(fonts, host):
    """Planted fault: a letter hook drawn at 0.9 of the model's size fails."""
    horn, model, first, last, at = HOSTS[host]
    run = points(fonts["Regular"][model])[first:last + 1]
    assert tip_misfit([(x * 0.9, y * 0.9, t) for x, y, t in run] + [(0, 0, None)] * 6, run, 1.0, 3)


@pytest.mark.parametrize("host", BAR_HOOKS)
def test_a_hook_lighter_than_the_bar_is_found(fonts, host):
    """Planted faults: the hook with its height squeezed to 0.8 (a stroke thinner than the bar, as the model hook is) and
    with its width squeezed to 0.8 (a thin arm) must each fail where the real hook passes."""
    font = fonts["Black"]
    letter, hook = path_of(font, host), path_of(font, HOSTS[host][0])
    assert not bar_hook_misfit(host, letter, hook, MODEL_TOP[host]['Black'])[0]
    x0, y0 = hook.bounds[0], hook.bounds[1]
    for fx, fy in ((1.0, 0.8), (0.8, 1.0)):
        squeezed = pathops.Path()
        hook.draw(TransformPen(squeezed.getPen(), (fx, 0, 0, fy, x0 * (1 - fx), y0 * (1 - fy))))
        assert bar_hook_misfit(host, letter, squeezed, MODEL_TOP[host]['Black'])[0], (fx, fy)
